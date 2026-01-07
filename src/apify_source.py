"""
Apify Data Source Connector
============================

Connects to Apify datasets and streams data efficiently.

Features:
- Automatic pagination
- Rate limiting
- Resume from checkpoint
- Handles Apify's API quirks
"""

from ingestion_pipeline import DataSource
from typing import Iterator, Dict, Any, Optional
import requests
import time
import os


class ApifySource(DataSource):
    """
    Stream data from Apify dataset
    
    Apify stores scraped data in datasets that expire after 7 days.
    This connector efficiently extracts all data before expiration.
    """
    
    def __init__(
        self,
        dataset_id: str,
        api_token: Optional[str] = None,
        format: str = 'json',  # json, csv, xlsx
        batch_size: int = 1000,  # Records per API call
        rate_limit_delay: float = 0.1,  # Seconds between requests
        start_offset: int = 0,  # For resuming
    ):
        """
        Initialize Apify source
        
        Args:
            dataset_id: Apify dataset ID
            api_token: Apify API token (or set APIFY_TOKEN env var)
            format: Data format (json, csv, xlsx)
            batch_size: Records to fetch per API call
            rate_limit_delay: Delay between API calls
            start_offset: Starting offset (for resuming interrupted runs)
        """
        self.dataset_id = dataset_id
        self.api_token = api_token or os.getenv('APIFY_TOKEN')
        self.format = format
        self.batch_size = batch_size
        self.rate_limit_delay = rate_limit_delay
        self.start_offset = start_offset
        
        if not self.api_token:
            raise ValueError(
                "Apify API token required. Set APIFY_TOKEN env var or pass api_token parameter"
            )
        
        self.base_url = f"https://api.apify.com/v2/datasets/{self.dataset_id}/items"
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {self.api_token}'
        })
        
        # Stats
        self.total_fetched = 0
        self.api_calls = 0
    
    def stream(self) -> Iterator[Dict[str, Any]]:
        """
        Stream records from Apify dataset
        
        Yields:
            Individual records from the dataset
        """
        
        offset = self.start_offset
        has_more = True
        
        print(f"Streaming from Apify dataset: {self.dataset_id}")
        
        while has_more:
            # Fetch batch
            batch, has_more = self._fetch_batch(offset)
            
            # Yield individual records
            for record in batch:
                yield record
                self.total_fetched += 1
            
            # Move to next batch
            offset += len(batch)
            
            # Rate limiting
            if has_more and self.rate_limit_delay > 0:
                time.sleep(self.rate_limit_delay)
            
            # Progress
            if self.total_fetched % 10000 == 0:
                print(f"  Fetched {self.total_fetched:,} records...")
    
    def _fetch_batch(self, offset: int) -> tuple[list, bool]:
        """
        Fetch a batch of records from Apify
        
        Args:
            offset: Starting offset for this batch
            
        Returns:
            (records, has_more) tuple
        """
        
        params = {
            'format': self.format,
            'offset': offset,
            'limit': self.batch_size,
            'clean': True,  # Return clean data
            'skipEmpty': True,  # Skip empty records
        }
        
        try:
            response = self.session.get(self.base_url, params=params)
            response.raise_for_status()
            
            self.api_calls += 1
            
            # Parse response
            if self.format == 'json':
                data = response.json()
            else:
                raise NotImplementedError(f"Format {self.format} not yet supported")
            
            # Check if there are more records
            has_more = len(data) == self.batch_size
            
            return data, has_more
            
        except requests.exceptions.RequestException as e:
            print(f"Error fetching from Apify: {e}")
            raise
    
    def get_dataset_info(self) -> Dict[str, Any]:
        """Get information about the dataset"""
        
        url = f"https://api.apify.com/v2/datasets/{self.dataset_id}"
        
        try:
            response = self.session.get(url)
            response.raise_for_status()
            return response.json()['data']
        except:
            return {}
    
    def get_name(self) -> str:
        """Get source name for logging"""
        return f"Apify Dataset ({self.dataset_id})"
    
    def get_stats(self) -> Dict[str, Any]:
        """Get source statistics"""
        return {
            'total_records_fetched': self.total_fetched,
            'api_calls_made': self.api_calls,
            'dataset_id': self.dataset_id
        }
    
    def close(self):
        """Clean up resources"""
        self.session.close()


# Example usage
if __name__ == "__main__":
    import sys
    from ingestion_pipeline import IngestionPipeline, PipelineConfig, EncodingSafety
    
    # Check for dataset ID
    if len(sys.argv) < 2:
        print("Usage: python apify_source.py <dataset_id>")
        print("\nExample:")
        print("  export APIFY_TOKEN=your_token_here")
        print("  python apify_source.py abc123def456")
        sys.exit(1)
    
    dataset_id = sys.argv[1]
    
    # Create source
    source = ApifySource(
        dataset_id=dataset_id,
        batch_size=1000,
        rate_limit_delay=0.1
    )
    
    # Configure pipeline
    config = PipelineConfig(
        batch_size=50_000,
        encoding_safety=EncodingSafety.SAFE,
        compression='snappy',
        deduplicate=False
    )
    
    # Run pipeline
    output_path = f"apify_{dataset_id}.parquet"
    
    pipeline = IngestionPipeline(
        source=source,
        output_path=output_path,
        config=config
    )
    
    stats = pipeline.run()
    
    print(f"\n✓ Data saved to: {output_path}")
    print(f"✓ Total records: {stats['total_records']:,}")
