# YAML Configuration Guide
# ========================

## Overview

The pipeline supports fully config-driven execution via YAML files. No Python code needed!

## File Structure

```yaml
pipelines:
  pipeline_name:
    description: "Optional description"
    
    source:
      type: apify | rest_api
      # ... source-specific config
    
    destination:
      path: /local/path.parquet | s3://bucket/path.parquet
    
    config:
      batch_size: 50000
      encoding_safety: safe | permissive | strict | none
      compression: snappy | gzip | zstd
      # ... other options
```

## Environment Variables

Use `${VAR_NAME}` syntax for environment variables:

```yaml
# Required variable (fails if not set)
api_token: ${APIFY_TOKEN}

# Optional with default
api_token: ${APIFY_TOKEN:-default_token}

# In paths
path: s3://bucket/${DATASET_ID}/data.parquet
```

## Source Types

### Apify Source

```yaml
source:
  type: apify
  dataset_id: abc123              # Required
  api_token: ${APIFY_TOKEN}       # Required (or env var)
  batch_size: 1000                # Optional, default 1000
  rate_limit_delay: 0.1           # Optional, default 0.1
  start_offset: 0                 # Optional, for resuming
  format: json                    # Optional: json, csv, xlsx
```

### REST API Source

```yaml
source:
  type: rest_api
  base_url: https://api.example.com/data  # Required
  
  # Pagination
  pagination_type: offset         # offset, cursor, page, none
  pagination_params:              # Optional, defaults based on type
    offset: skip                  # Custom parameter name
    limit: take
  page_size: 1000                 # Default 1000
  
  # For nested responses
  records_path: data.results      # Dot notation: response['data']['results']
  
  # For cursor pagination
  next_page_path: pagination.next # Path to next cursor in response
  
  # HTTP settings
  headers:                        # Optional custom headers
    Authorization: Bearer ${TOKEN}
    User-Agent: MyApp/1.0
  
  auth:                           # Optional HTTP Basic Auth
    type: basic
    username: ${USERNAME}
    password: ${PASSWORD}
  
  # Rate limiting
  rate_limit_delay: 0.5           # Seconds between requests
  max_pages: 100                  # Optional safety limit
```

## Destination

```yaml
destination:
  path: ./local/path.parquet      # Local file
  # OR
  path: s3://bucket/key.parquet   # S3 path (requires boto3)
```

Multiple output files are created automatically if data exceeds batch_size:
- `data.parquet`
- `data_part0001.parquet`
- `data_part0002.parquet`

## Pipeline Config

```yaml
config:
  # Batching
  batch_size: 50000               # Records to buffer before writing
                                  # Higher = faster, more memory
  
  # Encoding Safety (TOGGLEABLE!)
  encoding_safety: safe           # safe, permissive, strict, none
    # safe:       Auto-detect, fix mojibake (recommended for web data)
    # permissive: Replace bad chars with � (safe default)
    # strict:     Fail on encoding errors (good for testing)
    # none:       No checks (fastest, clean APIs only)
  
  # Compression
  compression: snappy             # snappy (fast), gzip, zstd (best)
  
  # Logging
  log_encoding_fixes: true        # Log when text is fixed
  
  # Schema
  validate_schema: true           # Validate schema consistency
  
  # Deduplication
  deduplicate: false              # Remove duplicates
  dedup_key: id                   # Field to deduplicate by (if deduplicate: true)
```

## Complete Examples

### Example 1: Simple Apify Extraction

```yaml
# simple.yaml
pipelines:
  extract:
    source:
      type: apify
      dataset_id: ${DATASET_ID}
      api_token: ${APIFY_TOKEN}
    
    destination:
      path: ./output.parquet
    
    config:
      batch_size: 50000
      encoding_safety: safe
      compression: snappy
```

Run with:
```bash
export APIFY_TOKEN=your_token
export DATASET_ID=abc123
python config_loader.py simple.yaml
```

### Example 2: Multiple Pipelines

```yaml
# multi.yaml
pipelines:
  dev:
    description: "Development pipeline - small batch for testing"
    source:
      type: apify
      dataset_id: ${DATASET_ID}
      api_token: ${APIFY_TOKEN}
    destination:
      path: ./dev_output.parquet
    config:
      batch_size: 1000
      encoding_safety: strict      # Fail fast for testing
  
  prod:
    description: "Production pipeline - optimized"
    source:
      type: apify
      dataset_id: ${DATASET_ID}
      api_token: ${APIFY_TOKEN}
      batch_size: 2000
    destination:
      path: s3://prod-bucket/data.parquet
    config:
      batch_size: 100000
      encoding_safety: safe
      compression: zstd
      deduplicate: true
      dedup_key: url
```

Run specific pipeline:
```bash
python config_loader.py multi.yaml --pipeline prod
```

List available pipelines:
```bash
python config_loader.py multi.yaml --list
```

### Example 3: REST API with Auth

```yaml
# api.yaml
pipelines:
  api_extract:
    source:
      type: rest_api
      base_url: https://api.example.com/v1/users
      pagination_type: offset
      page_size: 1000
      headers:
        Authorization: Bearer ${API_TOKEN}
      rate_limit_delay: 0.5
    
    destination:
      path: s3://data-lake/users/${DATE}.parquet
    
    config:
      batch_size: 50000
      encoding_safety: permissive
      compression: snappy
```

## CLI Usage

```bash
# Run default pipeline
python config_loader.py config.yaml

# Run specific pipeline
python config_loader.py config.yaml --pipeline prod

# List pipelines
python config_loader.py config.yaml --list

# Validate config
python config_loader.py config.yaml --validate

# With environment variables
export APIFY_TOKEN=abc123
export DATASET_ID=xyz789
python config_loader.py config.yaml
```

## Pagination Types

### Offset-based (most common)
```yaml
pagination_type: offset
pagination_params:
  offset: offset    # Parameter name for offset
  limit: limit      # Parameter name for limit
```

Example API calls:
- `GET /items?offset=0&limit=1000`
- `GET /items?offset=1000&limit=1000`

### Cursor-based (Twitter, Facebook, etc)
```yaml
pagination_type: cursor
pagination_params:
  cursor: cursor
  page_size: per_page
next_page_path: pagination.next_cursor
```

Example API calls:
- `GET /items?per_page=1000`
- `GET /items?cursor=abc123&per_page=1000`

### Page-based (simple)
```yaml
pagination_type: page
pagination_params:
  page: page
  page_size: per_page
```

Example API calls:
- `GET /items?page=1&per_page=1000`
- `GET /items?page=2&per_page=1000`

### None (single request)
```yaml
pagination_type: none
```

## Nested JSON Extraction

For APIs that return nested structures:

```json
{
  "status": "success",
  "data": {
    "results": [
      {"id": 1, "name": "Alice"},
      {"id": 2, "name": "Bob"}
    ]
  }
}
```

Use `records_path`:
```yaml
records_path: data.results
```

This extracts `response['data']['results']`.

## Tips

1. **Start with small batches** for testing:
   ```yaml
   config:
     batch_size: 1000
   source:
     max_pages: 5
   ```

2. **Use environment variables** for secrets:
   ```yaml
   api_token: ${APIFY_TOKEN}  # Never hardcode!
   ```

3. **Encoding safety levels**:
   - Development: `strict` (catch problems early)
   - Web scraping: `safe` (handles real-world mess)
   - Clean APIs: `permissive` or `none` (faster)

4. **Compression trade-offs**:
   - `snappy`: Fast, good compression (recommended)
   - `gzip`: Slower, better compression
   - `zstd`: Slowest, best compression (for archival)

5. **Deduplication** is useful for:
   - Incremental syncs
   - Unreliable APIs that return duplicates
   - Combining multiple runs

## Troubleshooting

**"Environment variable not set"**
```bash
export REQUIRED_VAR=value
# or use default: ${VAR:-default_value}
```

**"Pipeline not found"**
```bash
# List available pipelines
python config_loader.py config.yaml --list
```

**"Invalid encoding_safety"**
Valid values: `safe`, `permissive`, `strict`, `none` (lowercase)

**"Source type not supported"**
Currently supported: `apify`, `rest_api`

## See Also

- `configs/apify_to_s3.yaml` - Apify examples
- `configs/rest_api_examples.yaml` - REST API examples
- `demo_duckdb_pipeline.py` - Architecture overview
