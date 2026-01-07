# Data Ingestion Pipeline

Production-ready data ingestion pipeline for extracting data from APIs (Apify, REST) and loading to S3/Parquet with automatic memory management, encoding safety, and organized output paths.

## Features

✨ **Automatic Memory Management** - Just specify container size, we optimize batch sizes  
🔒 **Encoding Safety** - Handle web-scraped text with mixed encodings  
📦 **Parquet Output** - Compressed columnar format (10-100x smaller than JSON)  
🗂️ **Organized Paths** - Date-partitioned S3 structure for easy querying  
🐳 **Docker Ready** - CLI-based, no FastAPI overhead  
⚙️ **Config-Driven** - YAML configuration, no code required  
🚀 **Production-Grade** - Separate dev/staging/prod configs  

## Quick Start

### 1. Install

```bash
pip install -r requirements-duckdb.txt
```

### 2. Configure

```yaml
# configs/prod.yaml
pipelines:
  extract:
    source:
      type: apify
      dataset_id: ${DATASET_ID}
      api_token: ${APIFY_TOKEN}
    
    destination:
      path: s3://bucket/prod/{date}/dataset_{dataset_id}/{timestamp}.parquet
    
    config:
      container_memory: 1GB  # Auto-calculates optimal batch size
      encoding_safety: safe
      compression: zstd
```

### 3. Run

```bash
export APIFY_TOKEN=your_token
export DATASET_ID=abc123

python src/config_loader.py configs/prod.yaml
```

**Output:**
```
s3://bucket/prod/2024/01/15/dataset_abc123/1705334400.parquet
```

## Architecture

```
API Source (Apify/REST)
    ↓
Automatic Memory Management (based on container size)
    ↓
Encoding Safety (handle mixed encodings)
    ↓
DuckDB Batching (50K-250K records)
    ↓
Parquet Output (compressed, partitioned)
    ↓
S3 / Local Storage
```

## Memory Management

**The Problem:** Users don't know how much memory the pipeline uses internally.

**The Solution:** Just specify your container size!

```yaml
config:
  container_memory: 512MB  # That's it!
```

**What Happens:**
```
512MB Container:
├─ Fixed Overhead:  80MB  (Python + DuckDB)
├─ Safety Margin:   77MB  (15%)
├─ Available:       355MB (for data)
└─ Batch Target:    249MB (optimal)
```

### Memory by Container Size

| Container | Available | Batch Size | Records/Batch* |
|-----------|-----------|------------|----------------|
| 256MB | 138MB | 97MB | ~50K |
| 512MB | 355MB | 249MB | ~130K |
| 1GB | 790MB | 553MB | ~290K |
| 2GB | 1.6GB | 1.1GB | ~600K |

*For 2KB average record size

## Environments

Three configurations for different stages:

### Development (`configs/dev.yaml`)
```yaml
container_memory: 256MB
output: ./dev-data/
encoding_safety: strict  # Fail fast
compression: snappy      # Fast
```

### Staging (`configs/staging.yaml`)
```yaml
container_memory: 512MB
output: s3://bucket/staging/
encoding_safety: safe
compression: snappy
```

### Production (`configs/prod.yaml`)
```yaml
container_memory: 1GB
output: s3://bucket/prod/
encoding_safety: safe
compression: zstd  # Best compression
```

## Docker Usage

### Build

```dockerfile
docker build -t data-pipeline .
```

### Run

```bash
# Development
docker run --rm \
  -e DATASET_ID=abc123 \
  -v $(pwd)/dev-data:/app/dev-data \
  data-pipeline configs/dev.yaml

# Staging
docker run --rm \
  -e DATASET_ID=abc123 \
  -e APIFY_TOKEN=$APIFY_TOKEN \
  -v ~/.aws:/root/.aws:ro \
  data-pipeline configs/staging.yaml

# Production
docker run --rm \
  -e DATASET_ID=abc123 \
  -e APIFY_TOKEN=$APIFY_TOKEN \
  -v ~/.aws:/root/.aws:ro \
  data-pipeline configs/prod.yaml
```

## Kubernetes Deployment

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: data-ingestion
spec:
  schedule: "0 2 * * *"  # Daily at 2 AM
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: pipeline
            image: data-pipeline:v1.0.0
            args: ["configs/prod.yaml"]
            resources:
              limits:
                memory: 1Gi
            env:
            - name: DATASET_ID
              value: "abc123"
            - name: APIFY_TOKEN
              valueFrom:
                secretKeyRef:
                  name: apify-creds
                  key: token
```

## Configuration Reference

### Source Types

**Apify:**
```yaml
source:
  type: apify
  dataset_id: abc123
  api_token: ${APIFY_TOKEN}
  batch_size: 1000
```

**REST API:**
```yaml
source:
  type: rest_api
  base_url: https://api.example.com/data
  pagination_type: offset  # offset, cursor, page
  page_size: 1000
```

### Path Templates

Organize output with variables:

```yaml
# Date-first (recommended)
path: s3://bucket/{prefix}/{date}/dataset_{dataset_id}/{timestamp}.parquet

# Variables:
#   {prefix}       → prod, staging, dev
#   {date}         → 2024/01/15
#   {timestamp}    → 1705334400
#   {dataset_id}   → abc123
```

### Encoding Safety

Handle web-scraped text with mixed encodings:

```yaml
config:
  encoding_safety: safe  # safe, permissive, strict, none
```

- **safe**: Auto-detect encoding + fix mojibake (~400K rec/s)
- **permissive**: Replace bad bytes with � (~450K rec/s)  
- **strict**: Fail on errors (good for testing)
- **none**: No checks (~500K rec/s, risky)

### Record Size Limits

```yaml
config:
  max_record_size: 50MB
  oversized_action: truncate  # truncate, skip, fail
  truncate_fields: [transcript, html]
  truncate_to: 5MB
```

## Performance

**Example:** 10 million records, 50KB average

| Container | Duration | Throughput | Memory |
|-----------|----------|------------|--------|
| 512MB | 30 min | 5.5K rec/s | 450MB |
| 1GB | 15 min | 11K rec/s | 850MB |
| 2GB | 8 min | 21K rec/s | 1.6GB |

**Output:** 5GB JSON → 500MB Parquet (10x compression)

## Querying with Athena

```sql
CREATE EXTERNAL TABLE data (
  url STRING,
  title STRING,
  text STRING
)
PARTITIONED BY (
  prefix STRING,
  year STRING,
  month STRING,
  day STRING
)
STORED AS PARQUET
LOCATION 's3://bucket/';

-- Query production data from January
SELECT * FROM data
WHERE prefix='prod' 
  AND year='2024' 
  AND month='01';
```

## Documentation

- [Quick Start Guide](docs/QUICKSTART.md)
- [Configuration Reference](docs/CONFIG_GUIDE.md)
- [Environment Setup](docs/ENVIRONMENT_GUIDE.md)
- [Memory Management](docs/MEMORY_MANAGEMENT.md)

## Examples

- [Memory Management Demo](examples/demo_memory_management.py)
- [Pipeline Demo](examples/demo_duckdb_pipeline.py)
- [S3 Prefix Examples](scripts/prefix_usage_examples.sh)

## Requirements

- Python 3.11+
- DuckDB 0.10.0+
- Optional: boto3 (for S3), chardet + ftfy (for encoding safety)

## License

MIT License - see [LICENSE](LICENSE)

## Contributing

Contributions welcome! Please open an issue or PR.

## Support

- Issues: [GitHub Issues](https://github.com/yourusername/data-ingestion-pipeline/issues)
- Documentation: [docs/](docs/)
