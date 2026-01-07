# Memory Management Guide

## Overview

The pipeline automatically calculates optimal batch sizes based on your container memory. You just specify the container size!

## The Problem

Without automatic memory management:
- Users need to understand internal overhead
- Risk of OOM if batch size too high
- Inefficient if batch size too low
- Confusing raw byte values

## The Solution

```yaml
config:
  container_memory: 512MB  # Just this!
```

That's it! The pipeline handles everything else.

## How It Works

### Memory Breakdown

```
512MB Container:
├─ Fixed Overhead:  80MB  (Python + DuckDB + buffers)
├─ Safety Margin:   77MB  (15% of total)
├─ Available:       355MB (for data batching)
└─ Batch Target:    249MB (optimal, 70% of available)
```

### Automatic Calculation

1. **Reserve Fixed Overhead** - 80MB for Python runtime, DuckDB engine, network buffers
2. **Apply Safety Margin** - 15% kept free (configurable)
3. **Calculate Available Memory** - What's left for data
4. **Set Batch Target** - 70% of available (conservative)
5. **Set Batch Maximum** - 90% of available (hard limit)

## Memory by Container Size

| Container | Overhead | Safety | Available | Target Batch | Max Batch |
|-----------|----------|--------|-----------|--------------|-----------|
| 256MB | 80MB | 38MB | 138MB | 97MB | 124MB |
| 512MB | 80MB | 77MB | 355MB | 249MB | 320MB |
| 1GB | 80MB | 154MB | 790MB | 553MB | 711MB |
| 2GB | 80MB | 307MB | 1.6GB | 1.1GB | 1.5GB |
| 4GB | 80MB | 614MB | 3.4GB | 2.4GB | 3.1GB |

## Estimated Records per Batch

### Small API Records (1-2KB)

| Container | Batch Size | Records/Batch | Duration (1M records) |
|-----------|------------|---------------|-----------------------|
| 256MB | 97MB | ~50K | 12 min |
| 512MB | 249MB | ~130K | 5 min |
| 1GB | 553MB | ~290K | 2.5 min |

### Medium Records (10-20KB)

| Container | Batch Size | Records/Batch | Duration (1M records) |
|-----------|------------|---------------|-----------------------|
| 512MB | 249MB | ~13K | 6 min |
| 1GB | 553MB | ~29K | 3 min |
| 2GB | 1.1GB | ~61K | 1.5 min |

### Large Records (50-100KB) - Web Scraping

| Container | Batch Size | Records/Batch | Duration (1M records) |
|-----------|------------|---------------|-----------------------|
| 1GB | 553MB | ~6K | 8 min |
| 2GB | 1.1GB | ~12K | 4 min |
| 4GB | 2.4GB | ~26K | 2 min |

### Very Large Records (500KB-1MB) - YouTube Transcripts

| Container | Batch Size | Records/Batch | Duration (1M records) |
|-----------|------------|---------------|-----------------------|
| 2GB | 1.1GB | ~1.2K | 30 min |
| 4GB | 2.4GB | ~2.6K | 15 min |
| 8GB | 4.8GB | ~5.2K | 8 min |

## Configuration Options

### Basic (Recommended)

```yaml
config:
  container_memory: 512MB  # That's it!
```

### With Safety Margin Adjustment

```yaml
config:
  container_memory: 512MB
  memory_safety_margin: 20%  # More conservative (default: 15%)
```

### Advanced (Experts Only)

```yaml
config:
  container_memory: 512MB
  memory_safety_margin: 10%  # Aggressive
  
  # Override calculations (not recommended)
  advanced_override_fixed_overhead: 100
  advanced_override_batch_percent: 80
```

## Choosing Container Size

### By Use Case

**Small API (1-2KB records):**
- Development: 256MB
- Staging: 512MB
- Production: 512MB-1GB

**Web Scraping (10-50KB records):**
- Development: 256MB
- Staging: 512MB-1GB
- Production: 1GB-2GB

**YouTube Transcripts (100KB-1MB records):**
- Development: 512MB
- Staging: 1GB-2GB
- Production: 2GB-4GB

### By Volume

**Low Volume (< 1M records/day):**
- 512MB is plenty

**Medium Volume (1M-10M records/day):**
- 1GB-2GB for better throughput

**High Volume (10M+ records/day):**
- 2GB-4GB for maximum performance

## Cost Optimization

### Container Size vs Cost

**AWS ECS Fargate (us-east-1):**

| Container | vCPU | Cost/hour | Cost/day (1hr run) |
|-----------|------|-----------|---------------------|
| 512MB | 0.25 | $0.014 | $0.014 |
| 1GB | 0.5 | $0.028 | $0.028 |
| 2GB | 1.0 | $0.056 | $0.056 |
| 4GB | 2.0 | $0.112 | $0.112 |

**Google Cloud Run:**

| Container | Cost/hour | Cost/day (1hr run) |
|-----------|-----------|---------------------|
| 512MB | $0.010 | $0.010 |
| 1GB | $0.020 | $0.020 |
| 2GB | $0.040 | $0.040 |
| 4GB | $0.080 | $0.080 |

### Optimization Tips

1. **Start Small** - Begin with 512MB, increase if needed
2. **Monitor Usage** - Track actual memory consumption
3. **Adjust Based on Data** - Larger records need more memory
4. **Balance Speed vs Cost** - Larger = faster but more expensive

## Monitoring

### Key Metrics

```python
# In pipeline output
{
  'memory_config': {
    'container_mb': 512,
    'available_mb': 355,
    'batch_target_mb': 249,
    'batch_max_mb': 320
  },
  'actual_usage': {
    'peak_mb': 310,
    'avg_mb': 280,
    'utilization_percent': 61
  }
}
```

### CloudWatch Metrics (AWS)

- `MemoryUtilization` - Should stay < 85%
- `CPUUtilization` - Should be proportional
- `TaskCount` - Number of running tasks

### Alerts

```yaml
# Alert if memory > 90%
MemoryUtilization:
  threshold: 90
  action: alert + increase container size

# Alert if OOM
OOMKilled:
  action: alert + increase container size + review batch size
```

## Troubleshooting

### Out of Memory (OOM)

**Symptoms:**
- Container killed
- Exit code 137
- "Out of memory" errors

**Solutions:**
1. Increase container memory
2. Increase safety margin
3. Reduce max record size

```yaml
config:
  container_memory: 1GB  # Was 512MB
  memory_safety_margin: 20%  # Was 15%
  max_record_size: 20MB  # Was 50MB
```

### Underutilized Memory

**Symptoms:**
- Memory usage < 50%
- Slow processing
- Low throughput

**Solutions:**
1. Decrease container size (save money)
2. Decrease safety margin (use more memory)

```yaml
config:
  container_memory: 512MB  # Was 1GB
  memory_safety_margin: 10%  # Was 15%
```

### Variable Record Sizes

**Problem:** Some records huge, most small

**Solution:** Use record size limits

```yaml
config:
  max_record_size: 50MB
  oversized_action: truncate
  truncate_fields: [transcript, html]
```

## Best Practices

1. ✓ Start with recommended container size for your use case
2. ✓ Use default safety margin (15%) unless you have reason to change
3. ✓ Monitor actual memory usage for first few runs
4. ✓ Adjust container size based on real usage, not estimates
5. ✓ Set max record size to prevent OOM from outliers
6. ✓ Use truncate action for oversized records in production
7. ✓ Test in staging with production data before scaling
8. ✓ Set up alerts for OOM and high memory usage

## FAQ

**Q: Can I specify batch_size manually?**

A: Yes, but not recommended. The automatic calculation is safer and more efficient.

**Q: What if my records vary a lot in size?**

A: Use `max_record_size` and `oversized_action: truncate` to handle outliers.

**Q: Should I use the same container size for all datasets?**

A: No, adjust based on average record size. Small JSON = 512MB, Large HTML = 2GB.

**Q: How much does encoding safety affect memory?**

A: Safe mode uses ~5-10% more memory than none mode. Worth it for robustness.

**Q: Can I process multiple datasets in one container?**

A: Don't! Process one dataset per job for clean separation and easy retry.
