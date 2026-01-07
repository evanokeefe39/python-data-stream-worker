"""
Simplified Memory Management Demo
==================================

Shows how the new memory management system works.

Key improvement: Users just specify container_memory,
we automatically calculate optimal batch sizes!
"""

from memory_size import MemorySize
from memory_manager import MemoryManager


def demo_before_after():
    """Show the difference between old and new approach"""
    
    print("\n" + "="*70)
    print("BEFORE: Manual Configuration (Confusing!)")
    print("="*70)
    print("""
config:
  batch_size: 50000              # Is this right for my container?
  target_batch_bytes: 100000000  # What even is this number?
  memory_limit: 512MB            # How much can I actually use?
  
Problems:
  ✗ User needs to understand internal memory overhead
  ✗ Risk of OOM if batch_size too high
  ✗ Inefficient if batch_size too low
  ✗ Confusing raw byte values
    """)
    
    print("\n" + "="*70)
    print("AFTER: Simplified Configuration (Easy!)")
    print("="*70)
    print("""
config:
  container_memory: 512MB        # Just tell us what you have!
  
Benefits:
  ✓ Simple - one line!
  ✓ Safe - we calculate everything automatically
  ✓ Optimal - maximizes performance within constraints
  ✓ Transparent - we show you what we calculated
    """)


def demo_container_sizes():
    """Show recommendations for different container sizes"""
    
    print("\n" + "="*70)
    print("What Container Size Should I Use?")
    print("="*70)
    
    scenarios = [
        {
            'name': 'Small API (structured JSON)',
            'avg_record': '1KB',
            'containers': ['256MB', '512MB', '1GB']
        },
        {
            'name': 'Web Scraping (HTML + text)',
            'avg_record': '20KB',
            'containers': ['512MB', '1GB', '2GB']
        },
        {
            'name': 'YouTube Transcripts',
            'avg_record': '100KB',
            'containers': ['1GB', '2GB', '4GB']
        }
    ]
    
    for scenario in scenarios:
        print(f"\n{scenario['name']} (avg: {scenario['avg_record']})")
        print("-" * 60)
        
        record_size = MemorySize(scenario['avg_record'])
        
        for container in scenario['containers']:
            mgr = MemoryManager(container)
            records = mgr.estimate_records_per_batch(record_size)
            target = mgr.get_target_batch_size()
            
            print(f"  {container:<8} → {records:>8,} records/batch  ({target})")


def demo_yaml_configs():
    """Show example YAML configurations"""
    
    print("\n" + "="*70)
    print("Example YAML Configurations")
    print("="*70)
    
    print("\n# Minimal Configuration")
    print("-" * 60)
    print("""
pipelines:
  my_pipeline:
    source:
      type: apify
      dataset_id: ${APIFY_DATASET_ID}
      api_token: ${APIFY_TOKEN}
    
    destination:
      path: ./output.parquet
    
    config:
      container_memory: 512MB    # That's it!
      encoding_safety: safe
      compression: snappy
    """)
    
    print("\n# With Optional Tuning")
    print("-" * 60)
    print("""
pipelines:
  production:
    source:
      type: apify
      dataset_id: ${APIFY_DATASET_ID}
      api_token: ${APIFY_TOKEN}
    
    destination:
      path: s3://bucket/data.parquet
    
    config:
      container_memory: 1GB
      memory_safety_margin: 20%  # More conservative
      
      # Handle huge YouTube transcripts
      max_record_size: 50MB
      oversized_action: truncate
      
      encoding_safety: safe
      compression: zstd
      deduplicate: true
      dedup_key: url
    """)


def demo_memory_breakdown():
    """Show detailed memory breakdown"""
    
    print("\n" + "="*70)
    print("What Happens When You Specify container_memory: 512MB")
    print("="*70)
    
    mgr = MemoryManager('512MB')
    mgr.print_breakdown()
    
    print("What This Means:")
    print("-" * 60)
    print("  • We reserve 80MB for Python + DuckDB (fixed overhead)")
    print("  • We keep 77MB free as safety margin (15% of total)")
    print("  • We have 355MB available for data batching")
    print("  • We use 249MB per batch (optimal)")
    print("  • We never exceed 320MB per batch (hard limit)")
    print()
    print("Result: Safe, automatic, optimal performance!")
    print()


def demo_variable_records():
    """Show how we handle variable record sizes"""
    
    print("\n" + "="*70)
    print("Handling Variable Record Sizes")
    print("="*70)
    
    print("\nScenario: YouTube scraping with mixed sizes")
    print("-" * 60)
    
    records = [
        ('Short video metadata', '500B', 'green'),
        ('10 min video', '50KB', 'green'),
        ('1 hour podcast', '500KB', 'yellow'),
        ('2 hour conference', '5MB', 'red'),
    ]
    
    mgr = MemoryManager('512MB')
    target = mgr.get_target_batch_size()
    
    print(f"\nTarget batch size: {target}\n")
    
    for name, size_str, status in records:
        size = MemorySize(size_str)
        count = int(target.bytes / size.bytes)
        
        symbol = '✓' if status == 'green' else '⚠' if status == 'yellow' else '✗'
        
        print(f"  {symbol} {name:<25} {size_str:<10} → ~{count:,} per batch")
    
    print(f"\n  Strategy: Batch by total bytes, not count!")
    print(f"  • Accumulate until ~{target}")
    print(f"  • Handles mix of small and large records")
    print(f"  • Truncate records > 50MB if needed")
    print()


def demo_hosting_providers():
    """Show configurations for different hosting providers"""
    
    print("\n" + "="*70)
    print("Configurations for Different Hosting Providers")
    print("="*70)
    
    providers = [
        {
            'name': 'AWS Lambda',
            'sizes': ['512MB', '1GB', '2GB', '3GB'],
            'note': 'Pay per 100ms of execution'
        },
        {
            'name': 'Google Cloud Run',
            'sizes': ['512MB', '1GB', '2GB', '4GB'],
            'note': 'Auto-scales, pay per request'
        },
        {
            'name': 'AWS ECS / Fargate',
            'sizes': ['512MB', '1GB', '2GB', '4GB', '8GB'],
            'note': 'Long-running containers'
        },
        {
            'name': 'Kubernetes',
            'sizes': ['1GB', '2GB', '4GB', '8GB'],
            'note': 'Flexible resource allocation'
        }
    ]
    
    for provider in providers:
        print(f"\n{provider['name']}")
        print(f"  {provider['note']}")
        print(f"  Recommended sizes: {', '.join(provider['sizes'])}")
        
        # Show what you get with typical size
        size = provider['sizes'][1] if len(provider['sizes']) > 1 else provider['sizes'][0]
        mgr = MemoryManager(size)
        target = mgr.get_target_batch_size()
        print(f"  Example ({size}): {target} batch size")


def demo_cost_optimization():
    """Show how to optimize for cost"""
    
    print("\n" + "="*70)
    print("Cost Optimization Tips")
    print("="*70)
    
    print("""
1. Start Small, Scale Up
   • Begin with 512MB container
   • Monitor actual memory usage
   • Increase if hitting limits
   • Decrease if underutilized

2. Use Safety Margin Wisely
   • 15% (default): Balanced
   • 10%: Aggressive (more performance, some risk)
   • 20%: Conservative (safer, slightly slower)

3. Container Size vs. Speed
   • Larger containers → bigger batches → fewer writes → faster
   • But: pay for memory even if not fully used
   • Sweet spot: Usually 512MB-1GB for most workloads

4. Example Cost Comparison (Cloud Run)
   """)
    
    scenarios = [
        ('512MB container', '512MB', 300, 3.50),
        ('1GB container', '1GB', 180, 4.20),
        ('2GB container', '2GB', 120, 5.60),
    ]
    
    print(f"\n  Processing 1M YouTube records:")
    print(f"  {'Size':<18} {'Duration':<12} {'Cost':<10} {'Notes'}")
    print(f"  {'-'*60}")
    
    for name, size, duration, cost in scenarios:
        notes = "✓ Best value" if cost < 4.0 else "Fastest" if duration < 150 else ""
        print(f"  {name:<18} {duration}s{'':<8} ${cost:<9.2f} {notes}")
    
    print(f"\n  Winner: 512MB - good balance of cost and performance")
    print()


def main():
    """Run all demos"""
    
    print("""
╔═══════════════════════════════════════════════════════════════════╗
║                                                                   ║
║         SIMPLIFIED MEMORY MANAGEMENT - DEMO                       ║
║                                                                   ║
║  Just specify container_memory - we handle everything else!       ║
║                                                                   ║
╚═══════════════════════════════════════════════════════════════════╝
    """)
    
    demo_before_after()
    demo_memory_breakdown()
    demo_container_sizes()
    demo_variable_records()
    demo_yaml_configs()
    demo_hosting_providers()
    demo_cost_optimization()
    
    print("\n" + "="*70)
    print("Summary")
    print("="*70)
    print("""
✓ Simple: Just specify container_memory: 512MB
✓ Safe: Automatic safety margins, never OOM
✓ Optimal: We calculate best batch sizes
✓ Flexible: Works with any container size (256MB-8GB+)
✓ Transparent: Shows exactly what we calculated
✓ Cost-effective: Maximizes use of your resources

Quick Start:
  1. Choose container size based on your records
  2. Set container_memory in YAML
  3. Run pipeline
  4. We handle all the memory management!

Example:
  config:
    container_memory: 512MB    # That's it!
    """)


if __name__ == "__main__":
    main()
