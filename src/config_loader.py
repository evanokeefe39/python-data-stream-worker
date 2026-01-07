"""
YAML Configuration System for Data Ingestion Pipeline
======================================================

Enables config-driven pipelines without writing code.

Features:
- Define sources, destinations, and settings in YAML
- Multiple named pipelines in one file
- Environment variable interpolation
- Validation and defaults
"""

import yaml
import os
import re
from typing import Dict, Any, Optional
from pathlib import Path
from dataclasses import asdict

from ingestion_pipeline import (
    IngestionPipeline, 
    PipelineConfig, 
    EncodingSafety,
    DataSource
)
from apify_source import ApifySource
from rest_api_source import RestAPISource


class ConfigLoader:
    """Load and parse YAML configuration files"""
    
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.raw_config = None
        self.pipelines = {}
        
    def load(self) -> Dict[str, Any]:
        """Load YAML configuration file"""
        
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")
        
        with open(self.config_path, 'r') as f:
            content = f.read()
            
        # Interpolate environment variables
        content = self._interpolate_env_vars(content)
        
        # Parse YAML
        self.raw_config = yaml.safe_load(content)
        
        # Parse pipeline definitions
        if 'pipelines' in self.raw_config:
            for name, config in self.raw_config['pipelines'].items():
                self.pipelines[name] = config
        
        return self.raw_config
    
    def _interpolate_env_vars(self, content: str) -> str:
        """
        Replace ${VAR_NAME} with environment variable values
        
        Supports:
        - ${VAR} - required, fails if not set
        - ${VAR:-default} - optional with default
        """
        
        def replacer(match):
            var_expr = match.group(1)
            
            # Check for default value syntax
            if ':-' in var_expr:
                var_name, default = var_expr.split(':-', 1)
                return os.getenv(var_name, default)
            else:
                var_name = var_expr
                value = os.getenv(var_name)
                if value is None:
                    raise ValueError(f"Environment variable not set: {var_name}")
                return value
        
        # Replace ${VAR} or ${VAR:-default}
        pattern = r'\$\{([^}]+)\}'
        return re.sub(pattern, replacer, content)
    
    def get_pipeline_config(self, pipeline_name: str) -> Dict[str, Any]:
        """Get configuration for a specific pipeline"""
        
        if pipeline_name not in self.pipelines:
            available = ', '.join(self.pipelines.keys())
            raise ValueError(
                f"Pipeline '{pipeline_name}' not found. "
                f"Available pipelines: {available}"
            )
        
        return self.pipelines[pipeline_name]
    
    def list_pipelines(self) -> list[str]:
        """List all available pipeline names"""
        return list(self.pipelines.keys())


class PipelineFactory:
    """Create pipeline components from configuration"""
    
    @staticmethod
    def create_source(source_config: Dict[str, Any]) -> DataSource:
        """
        Create a data source from configuration
        
        Args:
            source_config: Dict with 'type' and type-specific parameters
            
        Returns:
            DataSource instance
        """
        
        source_type = source_config.get('type')
        
        if not source_type:
            raise ValueError("Source configuration missing 'type' field")
        
        if source_type == 'apify':
            return PipelineFactory._create_apify_source(source_config)
        
        elif source_type == 'rest_api':
            return PipelineFactory._create_rest_api_source(source_config)
        
        else:
            raise ValueError(f"Unknown source type: {source_type}")
    
    @staticmethod
    def _create_apify_source(config: Dict[str, Any]) -> ApifySource:
        """Create Apify source from config"""
        
        required = ['dataset_id']
        for field in required:
            if field not in config:
                raise ValueError(f"Apify source missing required field: {field}")
        
        return ApifySource(
            dataset_id=config['dataset_id'],
            api_token=config.get('api_token'),
            format=config.get('format', 'json'),
            batch_size=config.get('batch_size', 1000),
            rate_limit_delay=config.get('rate_limit_delay', 0.1),
            start_offset=config.get('start_offset', 0)
        )
    
    @staticmethod
    def _create_rest_api_source(config: Dict[str, Any]) -> RestAPISource:
        """Create REST API source from config"""
        
        required = ['base_url']
        for field in required:
            if field not in config:
                raise ValueError(f"REST API source missing required field: {field}")
        
        # Handle auth
        auth = None
        if 'auth' in config:
            auth_config = config['auth']
            if auth_config.get('type') == 'basic':
                auth = (auth_config['username'], auth_config['password'])
        
        return RestAPISource(
            base_url=config['base_url'],
            records_path=config.get('records_path'),
            pagination_type=config.get('pagination_type', 'offset'),
            pagination_params=config.get('pagination_params'),
            next_page_path=config.get('next_page_path'),
            page_size=config.get('page_size', 1000),
            headers=config.get('headers'),
            auth=auth,
            rate_limit_delay=config.get('rate_limit_delay', 0.1),
            max_pages=config.get('max_pages')
        )
    
    @staticmethod
    def create_pipeline_config(config: Dict[str, Any]) -> PipelineConfig:
        """
        Create PipelineConfig from configuration dict
        
        Args:
            config: Dict with pipeline settings
            
        Returns:
            PipelineConfig instance
        """
        
        # Parse encoding safety
        encoding_safety = config.get('encoding_safety', 'safe').upper()
        try:
            encoding_safety_enum = EncodingSafety[encoding_safety]
        except KeyError:
            valid = ', '.join([e.name for e in EncodingSafety])
            raise ValueError(
                f"Invalid encoding_safety: {encoding_safety}. "
                f"Valid values: {valid}"
            )
        
        return PipelineConfig(
            batch_size=config.get('batch_size', 50_000),
            encoding_safety=encoding_safety_enum,
            compression=config.get('compression', 'snappy'),
            log_encoding_fixes=config.get('log_encoding_fixes', True),
            validate_schema=config.get('validate_schema', True),
            deduplicate=config.get('deduplicate', False),
            dedup_key=config.get('dedup_key')
        )


class ConfigurablePipeline:
    """
    Run a pipeline from YAML configuration
    
    Simplifies running pipelines without writing Python code.
    """
    
    def __init__(self, config_file: str, pipeline_name: Optional[str] = None):
        """
        Initialize pipeline from config file
        
        Args:
            config_file: Path to YAML configuration file
            pipeline_name: Name of pipeline to run (if multiple in file)
        """
        self.config_loader = ConfigLoader(config_file)
        self.config_loader.load()
        
        # Determine which pipeline to use
        if pipeline_name:
            self.pipeline_name = pipeline_name
        else:
            # Use first pipeline if only one, otherwise require explicit name
            pipelines = self.config_loader.list_pipelines()
            if len(pipelines) == 0:
                raise ValueError("No pipelines defined in config file")
            elif len(pipelines) == 1:
                self.pipeline_name = pipelines[0]
            else:
                raise ValueError(
                    f"Multiple pipelines found: {', '.join(pipelines)}. "
                    f"Specify pipeline_name parameter."
                )
        
        self.pipeline_config = self.config_loader.get_pipeline_config(
            self.pipeline_name
        )
    
    def run(self) -> Dict[str, Any]:
        """
        Execute the configured pipeline
        
        Returns:
            Statistics from pipeline execution
        """
        
        print(f"\nRunning pipeline: {self.pipeline_name}")
        print(f"{'='*70}\n")
        
        # Create source
        source_config = self.pipeline_config.get('source')
        if not source_config:
            raise ValueError("Pipeline configuration missing 'source' section")
        
        source = PipelineFactory.create_source(source_config)
        
        # Get destination path
        destination = self.pipeline_config.get('destination')
        if not destination:
            raise ValueError("Pipeline configuration missing 'destination' section")
        
        output_path = destination.get('path')
        if not output_path:
            raise ValueError("Destination missing 'path' field")
        
        # Create pipeline config
        config_dict = self.pipeline_config.get('config', {})
        config = PipelineFactory.create_pipeline_config(config_dict)
        
        # Create and run pipeline
        pipeline = IngestionPipeline(
            source=source,
            output_path=output_path,
            config=config
        )
        
        stats = pipeline.run()
        
        return stats


# CLI for running from command line
def main():
    """Command line interface for config-driven pipelines"""
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Run data ingestion pipeline from YAML config'
    )
    parser.add_argument(
        'config_file',
        help='Path to YAML configuration file'
    )
    parser.add_argument(
        '--pipeline',
        '-p',
        help='Pipeline name (if config has multiple pipelines)'
    )
    parser.add_argument(
        '--list',
        '-l',
        action='store_true',
        help='List available pipelines and exit'
    )
    parser.add_argument(
        '--validate',
        '-v',
        action='store_true',
        help='Validate configuration and exit'
    )
    
    args = parser.parse_args()
    
    try:
        # Load config
        loader = ConfigLoader(args.config_file)
        loader.load()
        
        # List pipelines
        if args.list:
            pipelines = loader.list_pipelines()
            print(f"\nAvailable pipelines in {args.config_file}:")
            for name in pipelines:
                print(f"  • {name}")
            print()
            sys.exit(0)
        
        # Validate config
        if args.validate:
            print(f"\n✓ Configuration valid: {args.config_file}")
            print(f"\nPipelines found: {', '.join(loader.list_pipelines())}")
            sys.exit(0)
        
        # Run pipeline
        pipeline = ConfigurablePipeline(args.config_file, args.pipeline)
        stats = pipeline.run()
        
        print(f"\n✓ Pipeline completed successfully")
        print(f"Total records: {stats['total_records']:,}")
        
        sys.exit(0)
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
