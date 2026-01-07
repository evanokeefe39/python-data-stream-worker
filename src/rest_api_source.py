"""
Generic REST API Source Connector
==================================

Flexible connector for any REST API with pagination support.

Supports:
- Offset-based pagination
- Cursor-based pagination
- Page-based pagination
- Custom headers and auth
"""

from ingestion_pipeline import DataSource
from typing import Iterator, Dict, Any, Optional, Callable
import requests
import time


class RestAPISource(DataSource):
    """
    Generic REST API source with flexible pagination
    
    Handles most common API patterns without custom code.
    """
    
    def __init__(
        self,
        base_url: str,
        records_path: str = None,  # JSON path to records array (e.g., "data.items")
        pagination_type: str = 'offset',  # offset, cursor, page, none
        pagination_params: Optional[Dict[str, str]] = None,
        next_page_path: Optional[str] = None,  # JSON path to next page token/cursor
        page_size: int = 1000,
        headers: Optional[Dict[str, str]] = None,
        auth: Optional[tuple] = None,  # (username, password) for basic auth
        rate_limit_delay: float = 0.1,
        max_pages: Optional[int] = None,  # Safety limit
    ):
        """
        Initialize REST API source
        
        Args:
            base_url: API endpoint URL
            records_path: Dot notation path to records (e.g., "data.results")
            pagination_type: offset, cursor, page, or none
            pagination_params: Parameter names for pagination
                - offset: {'offset': 'offset', 'limit': 'limit'}
                - cursor: {'cursor': 'cursor', 'page_size': 'per_page'}
                - page: {'page': 'page', 'page_size': 'per_page'}
            next_page_path: JSON path to next cursor/token (for cursor pagination)
            page_size: Records per page
            headers: Custom HTTP headers
            auth: Basic auth tuple (username, password)
            rate_limit_delay: Seconds between requests
            max_pages: Maximum pages to fetch (safety limit)
        """
        self.base_url = base_url
        self.records_path = records_path
        self.pagination_type = pagination_type
        self.page_size = page_size
        self.next_page_path = next_page_path
        self.rate_limit_delay = rate_limit_delay
        self.max_pages = max_pages
        
        # Set default pagination params
        if pagination_params is None:
            if pagination_type == 'offset':
                pagination_params = {'offset': 'offset', 'limit': 'limit'}
            elif pagination_type == 'cursor':
                pagination_params = {'cursor': 'cursor', 'page_size': 'per_page'}
            elif pagination_type == 'page':
                pagination_params = {'page': 'page', 'page_size': 'per_page'}
        
        self.pagination_params = pagination_params or {}
        
        # Setup session
        self.session = requests.Session()
        if headers:
            self.session.headers.update(headers)
        if auth:
            self.session.auth = auth
        
        # Stats
        self.total_fetched = 0
        self.api_calls = 0
    
    def stream(self) -> Iterator[Dict[str, Any]]:
        """Stream records from API"""
        
        print(f"Streaming from REST API: {self.base_url}")
        
        page_num = 0
        has_more = True
        next_cursor = None
        
        while has_more:
            # Check page limit
            if self.max_pages and page_num >= self.max_pages:
                print(f"Reached max pages limit: {self.max_pages}")
                break
            
            # Fetch page
            records, next_cursor, has_more = self._fetch_page(page_num, next_cursor)
            
            # Yield records
            for record in records:
                yield record
                self.total_fetched += 1
            
            page_num += 1
            
            # Rate limiting
            if has_more and self.rate_limit_delay > 0:
                time.sleep(self.rate_limit_delay)
            
            # Progress
            if self.total_fetched % 10000 == 0:
                print(f"  Fetched {self.total_fetched:,} records...")
    
    def _fetch_page(
        self, 
        page_num: int, 
        cursor: Optional[str]
    ) -> tuple[list, Optional[str], bool]:
        """
        Fetch a page of data
        
        Returns:
            (records, next_cursor, has_more)
        """
        
        # Build params based on pagination type
        params = {}
        
        if self.pagination_type == 'offset':
            offset_param = self.pagination_params.get('offset', 'offset')
            limit_param = self.pagination_params.get('limit', 'limit')
            params[offset_param] = page_num * self.page_size
            params[limit_param] = self.page_size
        
        elif self.pagination_type == 'cursor':
            if cursor:
                cursor_param = self.pagination_params.get('cursor', 'cursor')
                params[cursor_param] = cursor
            page_size_param = self.pagination_params.get('page_size', 'per_page')
            params[page_size_param] = self.page_size
        
        elif self.pagination_type == 'page':
            page_param = self.pagination_params.get('page', 'page')
            page_size_param = self.pagination_params.get('page_size', 'per_page')
            params[page_param] = page_num + 1  # Pages usually start at 1
            params[page_size_param] = self.page_size
        
        # Make request
        try:
            response = self.session.get(self.base_url, params=params)
            response.raise_for_status()
            
            self.api_calls += 1
            data = response.json()
            
            # Extract records
            records = self._extract_records(data)
            
            # Determine if there are more pages
            if self.pagination_type == 'cursor' and self.next_page_path:
                next_cursor = self._get_nested_value(data, self.next_page_path)
                has_more = next_cursor is not None
            else:
                has_more = len(records) == self.page_size
            
            return records, next_cursor, has_more
            
        except requests.exceptions.RequestException as e:
            print(f"Error fetching from API: {e}")
            raise
    
    def _extract_records(self, data: Any) -> list:
        """Extract records from response using records_path"""
        
        if self.records_path:
            records = self._get_nested_value(data, self.records_path)
            if not isinstance(records, list):
                raise ValueError(f"Records path '{self.records_path}' did not return a list")
            return records
        else:
            # Assume response is the list of records
            if isinstance(data, list):
                return data
            else:
                raise ValueError("Response is not a list and no records_path specified")
    
    def _get_nested_value(self, data: Any, path: str) -> Any:
        """
        Get nested value using dot notation
        
        Example: "data.items" gets data['data']['items']
        """
        if not path:
            return data
        
        keys = path.split('.')
        value = data
        
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return None
            
            if value is None:
                return None
        
        return value
    
    def get_name(self) -> str:
        """Get source name for logging"""
        return f"REST API ({self.base_url})"
    
    def close(self):
        """Clean up resources"""
        self.session.close()


# Example usage
if __name__ == "__main__":
    from ingestion_pipeline import IngestionPipeline, PipelineConfig, EncodingSafety
    
    print("REST API Source Examples\n")
    
    # Example 1: JSONPlaceholder API (offset pagination)
    print("Example 1: Fetching posts from JSONPlaceholder")
    print("-" * 50)
    
    source1 = RestAPISource(
        base_url="https://jsonplaceholder.typicode.com/posts",
        pagination_type='none',  # This API returns all at once
        rate_limit_delay=0
    )
    
    config = PipelineConfig(
        batch_size=10,  # Small batch for demo
        encoding_safety=EncodingSafety.NONE,  # Clean data
        compression='snappy'
    )
    
    pipeline1 = IngestionPipeline(
        source=source1,
        output_path="jsonplaceholder_posts.parquet",
        config=config
    )
    
    # Uncomment to run:
    # stats1 = pipeline1.run()
    
    print("\nExample 2: GitHub API (cursor pagination)")
    print("-" * 50)
    print("""
    source2 = RestAPISource(
        base_url="https://api.github.com/repos/python/cpython/issues",
        records_path=None,  # Response is array directly
        pagination_type='page',
        pagination_params={'page': 'page', 'page_size': 'per_page'},
        page_size=100,
        headers={'Accept': 'application/vnd.github.v3+json'},
        max_pages=5  # Limit for demo
    )
    
    pipeline2 = IngestionPipeline(
        source=source2,
        output_path="github_issues.parquet",
        config=PipelineConfig(
            batch_size=500,
            encoding_safety=EncodingSafety.SAFE
        )
    )
    
    # stats2 = pipeline2.run()
    """)
    
    print("\nExample 3: Custom API with nested response")
    print("-" * 50)
    print("""
    source3 = RestAPISource(
        base_url="https://api.example.com/v1/data",
        records_path="data.results",  # Nested: response['data']['results']
        pagination_type='offset',
        pagination_params={'offset': 'skip', 'limit': 'take'},
        page_size=1000,
        headers={'Authorization': 'Bearer YOUR_TOKEN'},
        rate_limit_delay=0.5
    )
    
    pipeline3 = IngestionPipeline(
        source=source3,
        output_path="custom_api_data.parquet",
        config=PipelineConfig(
            batch_size=50000,
            encoding_safety=EncodingSafety.SAFE,
            deduplicate=True,
            dedup_key='id'
        )
    )
    
    # stats3 = pipeline3.run()
    """)
