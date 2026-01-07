# Quick Start Guide

Get started with the Data Ingestion Pipeline in 5 minutes.

## Installation

### 1. Clone Repository

```bash
git clone https://github.com/yourusername/data-ingestion-pipeline.git
cd data-ingestion-pipeline
```

### 2. Install Dependencies

```bash
pip install -r requirements-duckdb.txt
```

**Requirements:**
- Python 3.11+
- DuckDB 0.10.0+
- Optional: boto3 (S3), chardet + ftfy (encoding)

### 3. Set Environment Variables

```bash
export APIFY_TOKEN=your_apify_token
export DATASET_ID=your_dataset_id
```

## First Run (Local)

### Development Config

```bash
python src/config_loader.py configs/dev.yaml
```

**Output:**
```
./dev-data/2024/01/15/abc123_1705334400.parquet
```

### Inspect Output

```python
import pandas as pd
df = pd.read_parquet('dev-data/2024/01/15/abc123_1705334400.parquet')
print(df.head())
```

## Docker (Recommended)

### Build

```bash
docker build -t data-pipeline .
```

### Run Development

```bash
docker run --rm \
  -e DATASET_ID=abc123 \
  -e APIFY_TOKEN=$APIFY_TOKEN \
  -v $(pwd)/dev-data:/app/dev-data \
  data-pipeline configs/dev.yaml
```

### Run with S3 (Staging)

```bash
docker run --rm \
  -e DATASET_ID=abc123 \
  -e APIFY_TOKEN=$APIFY_TOKEN \
  -e AWS_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID \
  -e AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY \
  data-pipeline configs/staging.yaml
```

## Docker Compose

```bash
# Development
docker-compose --profile dev run --rm dev

# Staging
docker-compose --profile staging run --rm staging

# Production
docker-compose --profile prod run --rm prod
```

## Configuration

### Minimal Config

```yaml
# my-config.yaml
pipelines:
  extract:
    source:
      type: apify
      dataset_id: ${DATASET_ID}
      api_token: ${APIFY_TOKEN}
    
    destination:
      path: ./output/{date}/{dataset_id}.parquet
    
    config:
      container_memory: 512MB
      encoding_safety: safe
      compression: snappy
```

### Run Custom Config

```bash
python src/config_loader.py my-config.yaml
```

## Common Workflows

### 1. Local Development

```bash
# Quick test with small dataset
export DATASET_ID=test_123
python src/config_loader.py configs/dev.yaml

# Check output
ls -lh dev-data/
```

### 2. Test in Staging

```bash
# Test with production-sized data
export DATASET_ID=prod_dataset
docker run --rm \
  -e DATASET_ID=$DATASET_ID \
  -e APIFY_TOKEN=$APIFY_TOKEN \
  -v ~/.aws:/root/.aws:ro \
  data-pipeline configs/staging.yaml

# Verify in S3
aws s3 ls s3://bucket/staging/
```

### 3. Deploy to Production

```bash
# Tag version
docker tag data-pipeline:latest data-pipeline:v1.0.0

# Push to registry
docker push data-pipeline:v1.0.0

# Deploy to Kubernetes
kubectl apply -f k8s/prod-cronjob.yaml
```

## Kubernetes Deployment

### Create CronJob

```yaml
# k8s-cronjob.yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: data-pipeline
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

### Deploy

```bash
# Create secret
kubectl create secret generic apify-creds \
  --from-literal=token=$APIFY_TOKEN

# Deploy CronJob
kubectl apply -f k8s-cronjob.yaml

# Verify
kubectl get cronjobs
```

## Verify Output

### Query with DuckDB

```bash
duckdb
```

```sql
-- Query parquet directly
SELECT * FROM 's3://bucket/prod/2024/01/15/dataset_abc123/*.parquet'
LIMIT 10;

-- Count records
SELECT COUNT(*) FROM 's3://bucket/prod/**/*.parquet';
```

### Query with Athena

```sql
CREATE EXTERNAL TABLE data (
  url STRING,
  title STRING,
  text STRING
)
PARTITIONED BY (year STRING, month STRING, day STRING)
STORED AS PARQUET
LOCATION 's3://bucket/prod/';

SELECT COUNT(*) FROM data WHERE year='2024';
```

## Troubleshooting

### Issue: Module not found

```bash
# Make sure you're in the right directory
cd data-ingestion-pipeline

# Check Python path
export PYTHONPATH=$(pwd):$PYTHONPATH
```

### Issue: Out of memory

```bash
# Reduce container memory in config
container_memory: 256MB  # Instead of 512MB
```

### Issue: S3 access denied

```bash
# Check AWS credentials
aws s3 ls s3://your-bucket/

# Or set explicitly
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
```

### Issue: Encoding errors

```bash
# Use safe mode (auto-fixes)
encoding_safety: safe

# Or strict mode to catch errors
encoding_safety: strict
```

## Next Steps

1. **Read Configuration Guide** - [CONFIG_GUIDE.md](CONFIG_GUIDE.md)
2. **Set up Environments** - [ENVIRONMENT_GUIDE.md](ENVIRONMENT_GUIDE.md)
3. **Optimize Memory** - [MEMORY_MANAGEMENT.md](MEMORY_MANAGEMENT.md)
4. **Run Examples** - [../examples/](../examples/)

## Getting Help

- Issues: [GitHub Issues](https://github.com/yourusername/data-ingestion-pipeline/issues)
- Documentation: [docs/](.)
- Examples: [examples/](../examples/)
