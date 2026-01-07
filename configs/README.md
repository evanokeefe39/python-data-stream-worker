# Configuration Files

## Overview

This directory contains environment-specific configurations:

- **dev.yaml** - Development (local testing, 256MB)
- **staging.yaml** - Staging (pre-prod testing, 512MB)
- **prod.yaml** - Production (daily runs, 1GB)

## Quick Start

```bash
# Development
export DATASET_ID=abc123
python src/config_loader.py configs/dev.yaml

# Staging  
export DATASET_ID=abc123
export APIFY_TOKEN=your_token
python src/config_loader.py configs/staging.yaml

# Production
export DATASET_ID=abc123
export APIFY_TOKEN=your_token
python src/config_loader.py configs/prod.yaml
```

## Environment Comparison

| Setting | Dev | Staging | Production |
|---------|-----|---------|------------|
| Container | 256MB | 512MB | 1GB |
| Output | Local | S3 staging/ | S3 prod/ |
| Encoding | strict | safe | safe |
| Compression | snappy | snappy | zstd |
| Schedule | manual | every 2hrs | daily |

## Examples

The `examples/` directory contains additional configuration templates:

- **apify_simple.yaml** - Minimal Apify config
- **apify_to_s3.yaml** - Full Apify options
- **rest_api_examples.yaml** - REST API examples
- **single_dataset_organized.yaml** - Path template examples

## Documentation

See [../docs/CONFIG_GUIDE.md](../docs/CONFIG_GUIDE.md) for complete reference.
