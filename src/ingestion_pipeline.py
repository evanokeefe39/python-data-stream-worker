"""
DuckDB-Based Data Ingestion Pipeline
=====================================

Efficiently stream data from external sources → DuckDB buffer → Parquet/S3

Key Features:
- DuckDB for batching and schema inference
- Toggleable encoding safety for web-scraped data
- Memory-efficient streaming
- Direct Parquet output
- S3 support
"""

from abc import ABC, abstractmethod
from typing import Iterator, Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum
import duckdb
import json
import time
from datetime import datetime
from pathlib import Path


class EncodingSafety(str, Enum):
    """Encoding safety levels"""
    STRICT = "strict"      # Fail on encoding errors (good for testing)
    SAFE = "safe"          # Auto-detect and fix encoding issues (recommended)
    PERMISSIVE = "permissive"  # Replace bad chars with � 
    NONE = "none"          # No encoding checks (fast, risky)


@dataclass
class PipelineConfig:
    """Configuration for data pipeline"""
    batch_size: int = 50_000  # Records to buffer before writing
    encoding_safety: EncodingSafety = EncodingSafety.SAFE
    compression: str = "snappy"  # snappy, gzip, zstd
    log_encoding_fixes: bool = True  # Log when text is fixed
    validate_schema: bool = True  # Validate schema consistency
    deduplicate: bool = False  # Remove duplicates (requires unique key)
    dedup_key: Optional[str] = None  # Key for deduplication (e.g., 'id')


class EncodingCleaner:
    """Clean and normalize text with configurable safety levels"""
    
    def __init__(self, safety_level: EncodingSafety, log_fixes: bool = False):
        self.safety_level = safety_level
        self.log_fixes = log_fixes
        self.fixes_count = 0
        
        # Only import if needed
        if safety_level == EncodingSafety.SAFE:
            try:
                import chardet
                from ftfy import fix_text
                self.chardet = chardet
                self.fix_text = fix_text
            except ImportError:
                print("Warning: chardet or ftfy not installed. Install with:")
                print("  pip install chardet ftfy")
                self.safety_level = EncodingSafety.PERMISSIVE
    
    def clean_value(self, value: Any) -> Any:
        """Recursively clean all text in data structure"""
        if self.safety_level == EncodingSafety.NONE:
            return value
        
        if isinstance(value, bytes):
            return self._decode_bytes(value)
        
        elif isinstance(value, str):
            return self._clean_string(value)
        
        elif isinstance(value, dict):
            return {k: self.clean_value(v) for k, v in value.items()}
        
        elif isinstance(value, list):
            return [self.clean_value(item) for item in value]
        
        else:
            return value
    
    def _decode_bytes(self, data: bytes) -> str:
        """Decode bytes to string with appropriate safety level"""
        
        if self.safety_level == EncodingSafety.STRICT:
            # Fail on any encoding issues
            return data.decode('utf-8', errors='strict')
        
        elif self.safety_level == EncodingSafety.SAFE:
            # Try to detect encoding
            result = self.chardet.detect(data)
            encoding = result.get('encoding', 'utf-8')
            confidence = result.get('confidence', 0)
            
            if confidence > 0.7:
                try:
                    text = data.decode(encoding)
                    if self.log_fixes and encoding != 'utf-8':
                        self.fixes_count += 1
                    return text
                except:
                    pass
            
            # Fallback to permissive
            return data.decode('utf-8', errors='replace')
        
        elif self.safety_level == EncodingSafety.PERMISSIVE:
            # Replace bad chars with �
            return data.decode('utf-8', errors='replace')
        
        else:
            return data.decode('utf-8', errors='ignore')
    
    def _clean_string(self, text: str) -> str:
        """Clean string based on safety level"""
        
        if self.safety_level == EncodingSafety.SAFE:
            # Fix mojibake and normalize
            original = text
            text = self.fix_text(text)
            
            if self.log_fixes and text != original:
                self.fixes_count += 1
            
            # Normalize Unicode
            import unicodedata
            text = unicodedata.normalize('NFC', text)
        
        return text
    
    def get_stats(self) -> Dict[str, int]:
        """Get cleaning statistics"""
        return {
            'fixes_applied': self.fixes_count
        }


class DataSource(ABC):
    """Abstract base class for data sources"""
    
    @abstractmethod
    def stream(self) -> Iterator[Dict[str, Any]]:
        """
        Stream records from source.
        
        Yields:
            Dict containing record data
        """
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """Get source name for logging"""
        pass
    
    def close(self):
        """Clean up resources (optional)"""
        pass


class DuckDBBuffer:
    """
    DuckDB-based buffer for batching and writing Parquet
    
    Handles:
    - Schema inference
    - Type validation
    - Deduplication
    - Parquet writing
    """
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.conn = duckdb.connect(':memory:')
        self.table_created = False
        self.record_count = 0
        self.batch_count = 0
        
    def infer_schema(self, sample_records: List[Dict[str, Any]]) -> Dict[str, str]:
        """
        Infer schema from sample records using DuckDB
        
        Returns:
            Dict mapping column names to SQL types
        """
        if not sample_records:
            raise ValueError("Cannot infer schema from empty sample")
        
        # Create temporary table with sample
        self.conn.execute("DROP TABLE IF EXISTS _schema_sample")
        
        # Use DuckDB's JSON inference
        sample_json = [json.dumps(r) for r in sample_records]
        self.conn.execute("""
            CREATE TABLE _schema_sample AS 
            SELECT * FROM read_json_auto($1)
        """, [sample_json])
        
        # Get inferred schema
        schema = {}
        result = self.conn.execute("""
            SELECT column_name, data_type 
            FROM information_schema.columns 
            WHERE table_name = '_schema_sample'
        """).fetchall()
        
        for col_name, data_type in result:
            schema[col_name] = data_type
        
        self.conn.execute("DROP TABLE _schema_sample")
        
        return schema
    
    def create_table(self, schema: Dict[str, str]):
        """Create buffer table with given schema"""
        
        columns = ', '.join([f'"{name}" {dtype}' for name, dtype in schema.items()])
        
        self.conn.execute("DROP TABLE IF EXISTS buffer")
        self.conn.execute(f"CREATE TABLE buffer ({columns})")
        
        self.table_created = True
        self.schema = schema
    
    def insert_batch(self, records: List[Dict[str, Any]]):
        """Insert batch of records into buffer"""
        
        if not self.table_created:
            # Infer schema from first batch
            schema = self.infer_schema(records)
            self.create_table(schema)
        
        # Prepare insert statement
        columns = list(self.schema.keys())
        placeholders = ', '.join(['?' for _ in columns])
        
        # Convert records to tuples
        values = []
        for record in records:
            row = tuple(record.get(col) for col in columns)
            values.append(row)
        
        # Bulk insert
        self.conn.executemany(
            f'INSERT INTO buffer VALUES ({placeholders})',
            values
        )
        
        self.record_count += len(records)
    
    def deduplicate(self):
        """Remove duplicates based on configured key"""
        
        if not self.config.deduplicate or not self.config.dedup_key:
            return
        
        key = self.config.dedup_key
        
        before_count = self.conn.execute("SELECT COUNT(*) FROM buffer").fetchone()[0]
        
        # Keep first occurrence of each key
        self.conn.execute(f"""
            DELETE FROM buffer 
            WHERE rowid NOT IN (
                SELECT MIN(rowid) 
                FROM buffer 
                GROUP BY "{key}"
            )
        """)
        
        after_count = self.conn.execute("SELECT COUNT(*) FROM buffer").fetchone()[0]
        removed = before_count - after_count
        
        if removed > 0:
            print(f"  Removed {removed:,} duplicate records")
    
    def write_parquet(self, output_path: str):
        """
        Write buffer to Parquet file
        
        Args:
            output_path: Path to output file (local or s3://)
        """
        
        if self.record_count == 0:
            return
        
        # Deduplicate if configured
        self.deduplicate()
        
        # Write to Parquet
        self.conn.execute(f"""
            COPY buffer TO '{output_path}' 
            (FORMAT PARQUET, COMPRESSION '{self.config.compression}')
        """)
        
        self.batch_count += 1
    
    def clear_buffer(self):
        """Clear buffer after write"""
        self.conn.execute("DELETE FROM buffer")
        self.record_count = 0
    
    def get_stats(self) -> Dict[str, Any]:
        """Get buffer statistics"""
        
        current_count = 0
        if self.table_created:
            current_count = self.conn.execute(
                "SELECT COUNT(*) FROM buffer"
            ).fetchone()[0]
        
        return {
            'records_in_buffer': current_count,
            'batches_written': self.batch_count,
            'schema': self.schema if self.table_created else None
        }
    
    def close(self):
        """Close DuckDB connection"""
        self.conn.close()


class IngestionPipeline:
    """
    Main pipeline orchestrator
    
    Coordinates: Source → Cleaner → Buffer → Parquet
    """
    
    def __init__(
        self, 
        source: DataSource,
        output_path: str,
        config: Optional[PipelineConfig] = None
    ):
        self.source = source
        self.output_path = output_path
        self.config = config or PipelineConfig()
        
        # Initialize components
        self.cleaner = EncodingCleaner(
            self.config.encoding_safety,
            self.config.log_encoding_fixes
        )
        self.buffer = DuckDBBuffer(self.config)
        
        # Stats
        self.start_time = None
        self.total_records = 0
        self.batch_buffer = []
    
    def run(self) -> Dict[str, Any]:
        """
        Execute the ingestion pipeline
        
        Returns:
            Statistics about the run
        """
        
        self.start_time = time.time()
        
        print(f"\n{'='*70}")
        print(f"Starting Ingestion Pipeline")
        print(f"{'='*70}")
        print(f"Source:           {self.source.get_name()}")
        print(f"Output:           {self.output_path}")
        print(f"Batch size:       {self.config.batch_size:,}")
        print(f"Encoding safety:  {self.config.encoding_safety.value}")
        print(f"Compression:      {self.config.compression}")
        print(f"Deduplication:    {'Yes' if self.config.deduplicate else 'No'}")
        print(f"{'='*70}\n")
        
        try:
            # Stream and process
            for record in self.source.stream():
                # Clean encoding issues
                if self.config.encoding_safety != EncodingSafety.NONE:
                    record = self.cleaner.clean_value(record)
                
                # Add to batch
                self.batch_buffer.append(record)
                
                # Write batch when full
                if len(self.batch_buffer) >= self.config.batch_size:
                    self._write_batch()
            
            # Write remaining records
            if self.batch_buffer:
                self._write_batch()
            
            # Final stats
            stats = self._generate_stats()
            self._print_summary(stats)
            
            return stats
            
        except Exception as e:
            print(f"\n❌ Pipeline failed: {e}")
            raise
        
        finally:
            self.source.close()
            self.buffer.close()
    
    def _write_batch(self):
        """Write current batch to buffer and Parquet"""
        
        print(f"Processing batch {self.buffer.batch_count + 1} "
              f"({len(self.batch_buffer):,} records)...")
        
        # Insert into DuckDB buffer
        self.buffer.insert_batch(self.batch_buffer)
        
        # Determine output file path
        if self.buffer.batch_count == 0:
            # First batch - use base path
            output_file = self.output_path
        else:
            # Subsequent batches - append part number
            base = Path(self.output_path)
            output_file = str(base.parent / f"{base.stem}_part{self.buffer.batch_count:04d}{base.suffix}")
        
        # Write to Parquet
        self.buffer.write_parquet(output_file)
        
        self.total_records += len(self.batch_buffer)
        
        print(f"  ✓ Wrote {len(self.batch_buffer):,} records to {output_file}")
        
        # Clear buffers
        self.buffer.clear_buffer()
        self.batch_buffer = []
    
    def _generate_stats(self) -> Dict[str, Any]:
        """Generate final statistics"""
        
        duration = time.time() - self.start_time
        
        stats = {
            'status': 'success',
            'source': self.source.get_name(),
            'output_path': self.output_path,
            'total_records': self.total_records,
            'batches_written': self.buffer.batch_count,
            'duration_seconds': round(duration, 2),
            'throughput_records_per_sec': int(self.total_records / duration) if duration > 0 else 0,
            'encoding_safety': self.config.encoding_safety.value,
            'encoding_fixes': self.cleaner.get_stats(),
            'buffer_stats': self.buffer.get_stats(),
            'start_time': datetime.fromtimestamp(self.start_time).isoformat(),
            'end_time': datetime.now().isoformat(),
        }
        
        return stats
    
    def _print_summary(self, stats: Dict[str, Any]):
        """Print summary of pipeline execution"""
        
        print(f"\n{'='*70}")
        print(f"Pipeline Completed Successfully")
        print(f"{'='*70}")
        print(f"Total records:    {stats['total_records']:,}")
        print(f"Batches written:  {stats['batches_written']}")
        print(f"Duration:         {stats['duration_seconds']:.2f}s")
        print(f"Throughput:       {stats['throughput_records_per_sec']:,} records/sec")
        
        if stats['encoding_fixes']['fixes_applied'] > 0:
            print(f"Encoding fixes:   {stats['encoding_fixes']['fixes_applied']:,}")
        
        print(f"{'='*70}\n")


# Example usage
if __name__ == "__main__":
    # This will be replaced with actual sources in next files
    print("DuckDB Ingestion Pipeline - Core Framework")
    print("See apify_source.py and rest_api_source.py for implementations")
