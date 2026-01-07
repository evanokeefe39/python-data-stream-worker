"""
Path Template Resolver
======================

Resolves path templates with date/time and metadata variables.

Examples:
    s3://bucket/{date}/{dataset_id}/{timestamp}.parquet
    → s3://bucket/2024/01/15/abc123/1705334400.parquet
"""

from datetime import datetime
from typing import Dict, Any
import os


class PathTemplate:
    """Resolve path templates with variables"""
    
    @staticmethod
    def resolve(template: str, dataset_id: str = None, prefix: str = None, **extra_vars) -> str:
        """
        Resolve path template with variables
        
        Args:
            template: Path template with {variables}
            dataset_id: Dataset ID to use
            prefix: Optional prefix to prepend to path (e.g., 'staging', 'prod')
            **extra_vars: Additional variables
            
        Returns:
            Resolved path
            
        Available variables:
            {prefix}       → staging, prod, etc. (if provided)
            {date}         → 2024/01/15
            {date_dash}    → 2024-01-15
            {date_compact} → 20240115
            {year}         → 2024
            {month}        → 01
            {day}          → 15
            {timestamp}    → 1705334400
            {iso_time}     → 2024-01-15T10:30:00Z
            {dataset_id}   → abc123
        """
        
        now = datetime.utcnow()
        
        # Build variables dict
        variables = {
            'date': now.strftime('%Y/%m/%d'),
            'date_dash': now.strftime('%Y-%m-%d'),
            'date_compact': now.strftime('%Y%m%d'),
            'year': now.strftime('%Y'),
            'month': now.strftime('%m'),
            'day': now.strftime('%d'),
            'timestamp': str(int(now.timestamp())),
            'iso_time': now.isoformat() + 'Z',
        }
        
        # Add dataset_id if provided
        if dataset_id:
            variables['dataset_id'] = dataset_id
        
        # Add prefix if provided
        if prefix:
            variables['prefix'] = prefix
        
        # Add extra variables
        variables.update(extra_vars)
        
        # Also support environment variables in template
        # e.g., {DATASET_ID} or ${DATASET_ID}
        template = os.path.expandvars(template)
        
        # Replace variables
        resolved = template.format(**variables)
        
        return resolved


# Test
if __name__ == "__main__":
    templates = [
        "s3://bucket/{date}/{dataset_id}/{timestamp}.parquet",
        "s3://bucket/{prefix}/data/{year}/{month}/dataset_{dataset_id}.parquet",
        "s3://bucket/{prefix}/{date}/{dataset_id}.parquet",
        "./output/{prefix}_{date_compact}_{dataset_id}.parquet",
        "s3://bucket/{dataset_id}/{iso_time}.parquet",
    ]
    
    print("Path Template Examples:\n")
    
    for template in templates:
        resolved = PathTemplate.resolve(template, dataset_id="abc123", prefix="staging")
        print(f"Template: {template}")
        print(f"Resolved: {resolved}\n")
