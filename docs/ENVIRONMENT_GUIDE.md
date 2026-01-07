# Environment Configuration Comparison
# =====================================

## Quick Reference

| Setting | Dev | Staging | Production |
|---------|-----|---------|------------|
| **Container** | 256MB | 512MB | 1GB |
| **Batch Size** | 500 | 1,000 | 2,000 |
| **Output** | Local | S3 (staging/) | S3 (prod/) |
| **Encoding** | strict | safe | safe |
| **Compression** | snappy | snappy | zstd |
| **Oversized** | fail | truncate | truncate |
| **Max Record** | 10MB | 50MB | 100MB |
| **Dedupe** | no | yes | yes |
| **Schedule** | manual | hourly/2hrs | daily |
| **Retention** | manual | 30 days | forever |

## Detailed Comparison

### Development (dev.yaml)

**Purpose:** Fast feedback during development

**Container:** 256MB
- Why: Minimal resources for local testing
- Batch: ~97MB target, ~10K records
- Cost: Minimal

**Configuration:**
```yaml
container_memory: 256MB
memory_safety_margin: 20%  # Conservative
encoding_safety: strict    # Fail fast
max_record_size: 10MB      # Catch oversized early
oversized_action: fail     # Don't hide problems
compression: snappy        # Fast
deduplicate: false         # See all data
```

**Output:**
```
./dev-data/2024/01/15/abc123_1705334400.parquet
```

**Use Cases:**
- Local development
- Testing new features
- Debugging issues
- Schema exploration
- Quick iteration

**Run:**
```bash
python config_loader.py dev.yaml
```

---

### Staging (staging.yaml)

**Purpose:** Pre-production validation

**Container:** 512MB
- Why: Balance between cost and real testing
- Batch: ~249MB target, ~16K records  
- Cost: Medium

**Configuration:**
```yaml
container_memory: 512MB
memory_safety_margin: 15%
encoding_safety: safe      # Handle real data
max_record_size: 50MB      # Realistic limits
oversized_action: truncate # Like prod
compression: snappy        # Fast for testing
deduplicate: true          # Test prod logic
```

**Output:**
```
s3://my-bucket/staging/2024/01/15/dataset_abc123/1705334400.parquet
```

**Use Cases:**
- Pre-production testing
- Validating changes before prod
- Testing with production data
- Load testing
- Integration testing

**Run:**
```bash
docker run -e DATASET_ID=abc123 streaming-worker staging.yaml
```

**Lifecycle:** Delete after 30 days

---

### Production (prod.yaml)

**Purpose:** Production data extraction

**Container:** 1GB
- Why: Maximum throughput and stability
- Batch: ~553MB target, ~36K records
- Cost: Highest

**Configuration:**
```yaml
container_memory: 1GB
memory_safety_margin: 15%
encoding_safety: safe      # Robust
max_record_size: 100MB     # Large transcripts
oversized_action: truncate
compression: zstd          # Best compression
deduplicate: true
validate_schema: true      # Extra validation
```

**Output:**
```
s3://my-bucket/prod/2024/01/15/dataset_abc123/1705334400.parquet
```

**Use Cases:**
- Production data extraction
- Daily/scheduled jobs
- High-volume processing
- Long-term storage

**Run:**
```bash
# Kubernetes CronJob
kubectl apply -f k8s/prod-cronjob.yaml

# Or Cloud Run
gcloud run jobs execute apify-prod
```

**Lifecycle:** Retain forever

---

## Choosing the Right Environment

### Use Dev When:
- ✓ Making code changes
- ✓ Testing locally
- ✓ Debugging issues
- ✓ Learning the system
- ✓ Quick experiments

### Use Staging When:
- ✓ Testing before production
- ✓ Validating schema changes
- ✓ Load testing
- ✓ Testing with real data
- ✓ Training new team members

### Use Prod When:
- ✓ Daily scheduled extractions
- ✓ Business-critical data
- ✓ Long-term retention needed
- ✓ High reliability required
- ✓ Maximum performance needed

---

## Promotion Path

```
Development (local)
    ↓ [test passes]
Staging (S3 staging/)
    ↓ [validation passes]
Production (S3 prod/)
```

### Promotion Checklist

Before promoting staging → prod:
- [ ] Runs successfully in staging for 3+ days
- [ ] Output validated (schema, quality, completeness)
- [ ] Performance acceptable (duration, throughput)
- [ ] No errors or warnings
- [ ] Memory usage stable
- [ ] Monitoring configured
- [ ] Alerts set up
- [ ] Team notified
- [ ] Rollback plan ready

---

## Cost Comparison

**Example:** Processing 10M records daily

| Environment | Container | Runtime | Cost/day | Cost/month |
|-------------|-----------|---------|----------|------------|
| Dev | 256MB | 15 min | $0.10 | $3 |
| Staging | 512MB | 6 min | $0.30 | $9 |
| Production | 1GB | 3 min | $0.50 | $15 |

**S3 Storage:**
| Environment | Retention | Storage | Cost/month |
|-------------|-----------|---------|------------|
| Dev | Manual | ~1GB | $0.02 |
| Staging | 30 days | ~30GB | $0.70 |
| Production | Forever | ~300GB+ | $7.00+ |

**Total Monthly Cost:**
- Dev: ~$3 (minimal)
- Staging: ~$10 (testing)
- Production: ~$22+ (operational)

---

## Performance Comparison

**Processing 1M records (50KB avg each):**

| Environment | Duration | Throughput | Memory Peak |
|-------------|----------|------------|-------------|
| Dev | 12 min | 1,400 rec/s | 220MB |
| Staging | 5 min | 3,300 rec/s | 450MB |
| Production | 2.5 min | 6,600 rec/s | 850MB |

---

## Common Patterns

### Pattern 1: Daily Production + Staging Validation

```yaml
# Staging: Every 2 hours (test continuously)
schedule: "0 */2 * * *"

# Production: Daily at 2 AM
schedule: "0 2 * * *"
```

### Pattern 2: Development → Staging → Production

```bash
# 1. Test locally
python config_loader.py dev.yaml

# 2. Test in staging
docker run streaming-worker staging.yaml

# 3. Deploy to prod
kubectl apply -f prod-cronjob.yaml
```

### Pattern 3: Multiple Datasets

```bash
# Run each dataset separately for isolation
for dataset in abc123 def456 ghi789; do
  kubectl create job prod-$dataset \
    --from=cronjob/apify-prod \
    --env DATASET_ID=$dataset
done
```

---

## Troubleshooting by Environment

### Dev Issues
- Check local file permissions
- Verify API token
- Use strict mode to catch errors early
- Check dataset exists in Apify

### Staging Issues  
- Verify S3 permissions
- Check staging S3 lifecycle policy
- Compare with dev results
- Validate schema consistency

### Production Issues
- Check CloudWatch/logs
- Verify no breaking changes
- Compare with staging results
- Check memory/CPU usage
- Verify S3 costs haven't spiked
- Alert on-call team

---

## Best Practices

1. **Always test in dev first** - Catch issues early
2. **Use staging to mirror prod** - Same config, different prefix
3. **Pin versions in prod** - No surprises
4. **Monitor everything in prod** - Metrics, logs, alerts
5. **Set lifecycle policies** - Control costs
6. **Use IAM roles per env** - Least privilege
7. **Document runbooks** - How to respond to failures
8. **Regular reviews** - Optimize based on actual usage
