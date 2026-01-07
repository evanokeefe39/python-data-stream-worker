"""
Memory Manager
==============

Automatically calculates optimal batch sizes based on container memory.

The user just specifies total container memory, we handle internal allocation.
"""

from memory_size import MemorySize
from typing import Dict, Union


class MemoryManager:
    """
    Automatically manage memory allocation for data pipeline
    
    Given total container memory, calculates:
    - Fixed overhead (Python, DuckDB, network)
    - Safety margin (user-configurable)
    - Available memory for batching
    - Target and maximum batch sizes
    
    Example:
        mgr = MemoryManager(MemorySize('512MB'))
        mgr.print_breakdown()
        
        target = mgr.get_target_batch_size()  # ~249MB
        max_size = mgr.get_max_batch_size()   # ~320MB
    """
    
    # Fixed overhead in MB (Python runtime + DuckDB + network buffers)
    DEFAULT_FIXED_OVERHEAD_MB = 80
    
    # Minimum container size we support
    MINIMUM_CONTAINER_MB = 150
    
    def __init__(
        self,
        container_memory: Union[str, MemorySize],
        safety_margin_percent: float = 15,
        fixed_overhead_mb: int = None
    ):
        """
        Initialize memory manager
        
        Args:
            container_memory: Total container memory (e.g., '512MB')
            safety_margin_percent: Percent to keep free (default: 15%)
            fixed_overhead_mb: Override fixed overhead (advanced users only)
        """
        # Convert to MemorySize if needed
        if isinstance(container_memory, str):
            container_memory = MemorySize(container_memory)
        
        self.container_memory = container_memory
        self.safety_margin_percent = safety_margin_percent
        self.fixed_overhead_mb = fixed_overhead_mb or self.DEFAULT_FIXED_OVERHEAD_MB
        
        # Validate
        if self.container_memory.mb < self.MINIMUM_CONTAINER_MB:
            raise ValueError(
                f"Container too small: {self.container_memory}. "
                f"Minimum supported: {self.MINIMUM_CONTAINER_MB}MB. "
                f"Recommended: 256MB or higher."
            )
        
        # Calculate allocation
        self.breakdown = self._calculate_breakdown()
    
    def _calculate_breakdown(self) -> Dict[str, float]:
        """
        Calculate memory allocation breakdown
        
        Returns:
            Dict with memory allocation details (all in MB)
        """
        
        total_mb = self.container_memory.mb
        
        # Fixed overhead (Python, DuckDB, etc.)
        fixed_mb = self.fixed_overhead_mb
        
        # Safety margin (percent of total)
        safety_mb = total_mb * (self.safety_margin_percent / 100)
        
        # Available for data batching
        available_mb = total_mb - fixed_mb - safety_mb
        
        if available_mb < 50:
            raise ValueError(
                f"Not enough memory available for batching: {available_mb:.0f}MB. "
                f"With {total_mb:.0f}MB container, {fixed_mb:.0f}MB overhead, "
                f"and {safety_mb:.0f}MB safety margin, need at least 50MB available. "
                f"Try: larger container or smaller safety_margin_percent."
            )
        
        # Batch sizing strategy:
        # - Target: Use 70% of available (leaves room for spikes)
        # - Max: Use 90% of available (hard limit)
        batch_target_mb = available_mb * 0.7
        batch_max_mb = available_mb * 0.9
        
        return {
            'total_mb': total_mb,
            'fixed_overhead_mb': fixed_mb,
            'safety_margin_mb': safety_mb,
            'safety_margin_percent': self.safety_margin_percent,
            'available_mb': available_mb,
            'batch_target_mb': batch_target_mb,
            'batch_max_mb': batch_max_mb,
            'batch_target_percent_of_total': (batch_target_mb / total_mb) * 100,
        }
    
    def get_target_batch_size(self) -> MemorySize:
        """
        Get target batch size for optimal performance
        
        This is the recommended batch size that balances performance
        and memory safety.
        """
        return MemorySize(f"{self.breakdown['batch_target_mb']:.2f}MB")
    
    def get_max_batch_size(self) -> MemorySize:
        """
        Get maximum batch size (hard limit)
        
        Batches should never exceed this size to prevent OOM.
        """
        return MemorySize(f"{self.breakdown['batch_max_mb']:.2f}MB")
    
    def get_available_memory(self) -> MemorySize:
        """Get total available memory for batching"""
        return MemorySize(f"{self.breakdown['available_mb']:.2f}MB")
    
    def print_breakdown(self):
        """Print memory allocation breakdown for user"""
        
        b = self.breakdown
        
        print(f"\nMemory Configuration")
        print(f"{'='*60}")
        print(f"Container Memory:     {self.container_memory}")
        print(f"\nBreakdown:")
        print(f"  Fixed Overhead:     {b['fixed_overhead_mb']:.0f}MB  (Python + DuckDB + buffers)")
        print(f"  Safety Margin:      {b['safety_margin_mb']:.0f}MB  ({b['safety_margin_percent']:.0f}% of total)")
        print(f"  Available:          {b['available_mb']:.0f}MB  (for data batching)")
        print(f"\nBatch Sizing:")
        print(f"  Target:             {b['batch_target_mb']:.0f}MB  (optimal, {b['batch_target_percent_of_total']:.0f}% of total)")
        print(f"  Maximum:            {b['batch_max_mb']:.0f}MB  (hard limit)")
        print(f"{'='*60}\n")
    
    def estimate_records_per_batch(self, avg_record_size: MemorySize) -> int:
        """
        Estimate how many records will fit in a batch
        
        Args:
            avg_record_size: Average size of one record
            
        Returns:
            Estimated number of records per batch
        """
        target = self.get_target_batch_size()
        
        # Account for overhead multiplier
        # Raw data + DuckDB (0.6x) + Parquet writing (0.3x) ≈ 1.9x
        overhead_multiplier = 1.9
        
        effective_record_size = avg_record_size.bytes * overhead_multiplier
        
        records = int(target.bytes / effective_record_size)
        
        # Clamp to reasonable range
        return max(100, min(records, 1_000_000))
    
    def should_flush_batch(
        self, 
        current_batch_size: MemorySize, 
        next_record_size: MemorySize
    ) -> bool:
        """
        Determine if batch should be flushed before adding next record
        
        Args:
            current_batch_size: Current batch size in bytes
            next_record_size: Size of next record to add
            
        Returns:
            True if batch should be flushed
        """
        target = self.get_target_batch_size()
        max_size = self.get_max_batch_size()
        
        new_size = current_batch_size + next_record_size
        
        # Must flush if would exceed max
        if new_size > max_size:
            return True
        
        # Should flush if exceeds target (gentle recommendation)
        if new_size > target:
            return True
        
        return False


def show_memory_breakdown_table():
    """
    Show memory allocation for different container sizes
    
    Helps users choose appropriate container size.
    """
    
    print("\n" + "="*90)
    print("Memory Allocation by Container Size")
    print("="*90)
    print(f"{'Container':<12} {'Overhead':<12} {'Safety':<12} {'Available':<12} {'Target Batch':<15} {'Max Batch':<12}")
    print("-"*90)
    
    sizes = ['256MB', '512MB', '768MB', '1GB', '2GB', '4GB', '8GB']
    
    for size in sizes:
        try:
            mgr = MemoryManager(MemorySize(size))
            b = mgr.breakdown
            
            print(
                f"{size:<12} "
                f"{b['fixed_overhead_mb']:.0f}MB{'':<8} "
                f"{b['safety_margin_mb']:.0f}MB{'':<8} "
                f"{b['available_mb']:.0f}MB{'':<8} "
                f"{b['batch_target_mb']:.0f}MB{'':<11} "
                f"{b['batch_max_mb']:.0f}MB"
            )
        except ValueError as e:
            print(f"{size:<12} {str(e)}")
    
    print("="*90)
    print("\nRecommendations:")
    print("  • Minimum:       256MB  (light workloads, small records)")
    print("  • Light:         512MB  (typical API ingestion)")
    print("  • Standard:      1GB    (web scraping, moderate loads)")
    print("  • Heavy:         2GB+   (large records, high throughput)")
    print("  • Very Heavy:    4GB+   (massive records, maximum performance)")
    print()


def example_usage():
    """Show example usage of MemoryManager"""
    
    print("\n" + "="*60)
    print("Example: 512MB Container")
    print("="*60)
    
    # Create manager
    mgr = MemoryManager(MemorySize('512MB'))
    
    # Show breakdown
    mgr.print_breakdown()
    
    # Get batch sizes
    target = mgr.get_target_batch_size()
    max_size = mgr.get_max_batch_size()
    
    print(f"Batch Sizes:")
    print(f"  Target: {target} ({target.bytes:,} bytes)")
    print(f"  Max:    {max_size} ({max_size.bytes:,} bytes)")
    
    # Estimate records per batch
    print(f"\nEstimated Records per Batch:")
    
    scenarios = [
        ('Small JSON (API)', MemorySize('500B')),
        ('Medium JSON', MemorySize('2KB')),
        ('Large JSON', MemorySize('10KB')),
        ('With HTML', MemorySize('50KB')),
        ('YouTube transcript', MemorySize('500KB')),
    ]
    
    for name, size in scenarios:
        count = mgr.estimate_records_per_batch(size)
        print(f"  {name:<25} {str(size):<10} → ~{count:,} records/batch")
    
    print()


if __name__ == "__main__":
    # Run tests
    print("Testing MemoryManager...\n")
    
    # Test basic functionality
    mgr = MemoryManager('512MB')
    assert mgr.container_memory == MemorySize('512MB')
    assert mgr.get_target_batch_size() < mgr.get_max_batch_size()
    assert mgr.get_max_batch_size() < mgr.container_memory
    
    print("✓ Basic tests passed\n")
    
    # Show examples
    example_usage()
    show_memory_breakdown_table()
    
    # Test different safety margins
    print("\n" + "="*60)
    print("Effect of Safety Margin (512MB container)")
    print("="*60)
    
    for margin in [10, 15, 20, 25]:
        mgr = MemoryManager('512MB', safety_margin_percent=margin)
        target = mgr.get_target_batch_size()
        print(f"  {margin}% margin: {target} target batch size")
    
    print()
