#!/bin/bash
# Prefix Usage Examples
# =====================
#
# Shows how to use the {prefix} variable for environment separation

echo "╔═══════════════════════════════════════════════════════════════════╗"
echo "║                                                                   ║"
echo "║  Path Prefix for Environment Separation                          ║"
echo "║                                                                   ║"
echo "╚═══════════════════════════════════════════════════════════════════╝"
echo ""

# Why use prefix?
# ===============
cat << 'EOF'
WHY USE PREFIX?

1. Environment Separation
   - Keep staging/prod data separate in same bucket
   - Easy to grant different IAM permissions
   - Clear data ownership

2. Cost Tracking
   - Tag S3 prefixes for cost allocation
   - Track storage costs per environment
   - Optimize lifecycle policies per env

3. Data Lifecycle
   - Staging: Delete after 30 days
   - Prod: Retain forever
   - Dev: Delete after 7 days

4. Easy Testing
   - Test in staging without affecting prod
   - Compare staging vs prod results
   - Promote staging → prod when validated

EOF

# Configuration patterns
# ======================
echo "CONFIGURATION PATTERNS"
echo "======================================================================"
echo ""

echo "Pattern 1: Hardcoded Prefix"
echo "----------------------------------------------------------------------"
cat << 'EOF'
# config.yaml
destination:
  path: s3://bucket/{prefix}/{date}/{dataset_id}/{timestamp}.parquet
  prefix: prod  # Hardcoded

# Output:
# s3://bucket/prod/2024/01/15/dataset_abc123/1705334400.parquet
EOF
echo ""

echo "Pattern 2: From Environment Variable"
echo "----------------------------------------------------------------------"
cat << 'EOF'
# config.yaml
destination:
  path: s3://bucket/{prefix}/{date}/{dataset_id}/{timestamp}.parquet
  prefix: ${PREFIX}  # From env var

# Usage:
export PREFIX=staging
docker run -e PREFIX=staging streaming-worker config.yaml

# Output:
# s3://bucket/staging/2024/01/15/dataset_abc123/1705334400.parquet
EOF
echo ""

echo "Pattern 3: With Default"
echo "----------------------------------------------------------------------"
cat << 'EOF'
# config.yaml
destination:
  path: s3://bucket/{prefix}/{date}/{dataset_id}/{timestamp}.parquet
  prefix: ${PREFIX:-prod}  # Default to 'prod' if not set

# Usage without PREFIX:
docker run streaming-worker config.yaml
# → s3://bucket/prod/...

# Usage with PREFIX:
docker run -e PREFIX=staging streaming-worker config.yaml
# → s3://bucket/staging/...
EOF
echo ""

echo "Pattern 4: Different Prefixes for Different Pipelines"
echo "----------------------------------------------------------------------"
cat << 'EOF'
# config.yaml
pipelines:
  production:
    destination:
      path: s3://bucket/{prefix}/{date}/{dataset_id}.parquet
      prefix: prod
  
  staging:
    destination:
      path: s3://bucket/{prefix}/{date}/{dataset_id}.parquet
      prefix: staging
  
  dev:
    destination:
      path: ./local/{prefix}/{dataset_id}.parquet
      prefix: dev

# Usage:
python config_loader.py config.yaml --pipeline production  # → prod/
python config_loader.py config.yaml --pipeline staging     # → staging/
python config_loader.py config.yaml --pipeline dev         # → dev/
EOF
echo ""

# Docker examples
# ===============
echo ""
echo "DOCKER EXAMPLES"
echo "======================================================================"
echo ""

echo "Example 1: Staging Extraction"
echo "----------------------------------------------------------------------"
cat << 'EOF'
docker run --rm \
  -e APIFY_TOKEN=$APIFY_TOKEN \
  -e DATASET_ID=abc123 \
  -e PREFIX=staging \
  -v ~/.aws:/root/.aws:ro \
  streaming-worker \
  config.yaml --pipeline with_prefix

# Output: s3://bucket/staging/2024/01/15/dataset_abc123/1705334400.parquet
EOF
echo ""

echo "Example 2: Production Extraction"
echo "----------------------------------------------------------------------"
cat << 'EOF'
docker run --rm \
  -e APIFY_TOKEN=$APIFY_TOKEN \
  -e DATASET_ID=abc123 \
  -e PREFIX=prod \
  -v ~/.aws:/root/.aws:ro \
  streaming-worker \
  config.yaml --pipeline with_prefix

# Output: s3://bucket/prod/2024/01/15/dataset_abc123/1705334400.parquet
EOF
echo ""

echo "Example 3: Multiple Environments in Parallel"
echo "----------------------------------------------------------------------"
cat << 'EOF'
# Extract to staging
docker run -d -e PREFIX=staging -e DATASET_ID=abc123 streaming-worker config.yaml &

# Extract to prod
docker run -d -e PREFIX=prod -e DATASET_ID=abc123 streaming-worker config.yaml &

# Results:
# s3://bucket/staging/2024/01/15/dataset_abc123/1705334400.parquet
# s3://bucket/prod/2024/01/15/dataset_abc123/1705334401.parquet
EOF
echo ""

# Kubernetes examples
# ===================
echo ""
echo "KUBERNETES EXAMPLES"
echo "======================================================================"
echo ""

cat << 'EOF'
# Staging CronJob
apiVersion: batch/v1
kind: CronJob
metadata:
  name: apify-staging
spec:
  schedule: "0 */2 * * *"  # Every 2 hours
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: extractor
            image: streaming-worker
            env:
            - name: PREFIX
              value: "staging"
            - name: DATASET_ID
              value: "abc123"

---
# Production CronJob
apiVersion: batch/v1
kind: CronJob
metadata:
  name: apify-prod
spec:
  schedule: "0 2 * * *"  # Daily at 2 AM
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: extractor
            image: streaming-worker
            env:
            - name: PREFIX
              value: "prod"
            - name: DATASET_ID
              value: "abc123"
EOF
echo ""

# S3 bucket structure
# ===================
echo ""
echo "S3 BUCKET STRUCTURE"
echo "======================================================================"
echo ""

cat << 'EOF'
s3://my-data-bucket/
├── prod/              ← Production data
│   ├── 2024/
│   │   └── 01/
│   │       └── 15/
│   │           ├── dataset_abc123/
│   │           │   └── 1705334400.parquet
│   │           └── dataset_def456/
│   │               └── 1705334500.parquet
│   └── [lifecycle: never delete]
│
├── staging/           ← Staging data
│   ├── 2024/
│   │   └── 01/
│   │       └── 15/
│   │           └── dataset_abc123/
│   │               └── 1705334400.parquet
│   └── [lifecycle: delete after 30 days]
│
└── dev/               ← Dev/test data
    ├── 2024/
    │   └── 01/
    │       └── 15/
    │           └── dataset_abc123/
    │               └── 1705334400.parquet
    └── [lifecycle: delete after 7 days]
EOF
echo ""

# IAM policy example
# ==================
echo ""
echo "IAM POLICY EXAMPLE"
echo "======================================================================"
echo ""

cat << 'EOF'
# Staging can only write to staging/
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject"],
      "Resource": "arn:aws:s3:::my-bucket/staging/*"
    }
  ]
}

# Production can only write to prod/
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject"],
      "Resource": "arn:aws:s3:::my-bucket/prod/*"
    }
  ]
}
EOF
echo ""

# Athena queries
# ==============
echo ""
echo "ATHENA QUERIES WITH PREFIX"
echo "======================================================================"
echo ""

cat << 'EOF'
-- Create table with prefix partition
CREATE EXTERNAL TABLE apify_data (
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
LOCATION 's3://my-bucket/';

-- Add partitions
MSCK REPAIR TABLE apify_data;

-- Query only production data
SELECT * FROM apify_data
WHERE prefix = 'prod'
  AND year = '2024'
  AND month = '01';

-- Compare staging vs prod counts
SELECT 
  prefix,
  COUNT(*) as record_count
FROM apify_data
WHERE year = '2024' AND month = '01'
GROUP BY prefix;

-- Find data in staging not in prod
SELECT s.* 
FROM apify_data s
LEFT JOIN apify_data p 
  ON s.url = p.url AND p.prefix = 'prod'
WHERE s.prefix = 'staging'
  AND p.url IS NULL;
EOF
echo ""

# Best practices
# ==============
echo ""
echo "BEST PRACTICES"
echo "======================================================================"
echo ""

cat << 'EOF'
✓ Use prefix for environment separation (staging/prod/dev)
✓ Set S3 lifecycle policies per prefix
✓ Use IAM policies to restrict access per prefix
✓ Keep prefix names short and lowercase (prod, staging, dev)
✓ Use consistent prefix across all datasets
✓ Tag S3 objects with prefix for cost allocation
✓ Test in staging before promoting to prod

Common prefix names:
  • prod, production     → Production data
  • staging, stage       → Staging/QA data
  • dev, development     → Development data
  • test                 → Testing data
  • archive              → Archived data
  • raw                  → Raw unprocessed data
  • processed            → Processed data
EOF
echo ""
