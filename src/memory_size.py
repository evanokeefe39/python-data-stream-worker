"""
Memory Size Utilities
=====================

Human-readable memory size parsing and formatting.

Examples:
    size = MemorySize('512MB')
    print(size.bytes)      # 536870912
    print(size.mb)         # 512.0
    print(str(size))       # 512.0MB
    
    # Arithmetic
    half = size / 2
    double = size * 2
    total = size + MemorySize('256MB')
"""

import re
from typing import Union


class MemorySize:
    """
    Parse and convert human-readable memory sizes
    
    Supports units: B, KB, MB, GB, TB (binary, base 1024)
    Also supports: KiB, MiB, GiB, TiB (explicit binary notation)
    
    Examples:
        MemorySize('512MB').bytes    # 536,870,912
        MemorySize('1.5GB').mb       # 1,536
        MemorySize('100 MB').bytes   # 104,857,600
        MemorySize(1024)             # 1024 bytes
    """
    
    # Binary units (base 1024) - standard for computing
    UNITS = {
        'B': 1,
        'KB': 1024,
        'MB': 1024 ** 2,
        'GB': 1024 ** 3,
        'TB': 1024 ** 4,
        'PB': 1024 ** 5,
        
        # Explicit binary notation (unambiguous)
        'KIB': 1024,
        'MIB': 1024 ** 2,
        'GIB': 1024 ** 3,
        'TIB': 1024 ** 4,
        'PIB': 1024 ** 5,
    }
    
    def __init__(self, size: Union[str, int, float, 'MemorySize']):
        """
        Initialize from string, number, or another MemorySize
        
        Args:
            size: '512MB', '1.5GB', 1024 (bytes), MemorySize instance
        """
        if isinstance(size, MemorySize):
            self.bytes = size.bytes
        elif isinstance(size, (int, float)):
            self.bytes = int(size)
        else:
            self.bytes = self._parse(str(size))
    
    def _parse(self, size_str: str) -> int:
        """Parse string like '512MB' to bytes"""
        
        # Remove whitespace
        size_str = size_str.strip().upper()
        
        # Handle percentage (for special cases)
        if size_str.endswith('%'):
            raise ValueError(
                "Percentage not supported for MemorySize. "
                "Use it as a separate parameter."
            )
        
        # Match number and unit
        # Supports: 512MB, 1.5GB, 512 MB, etc.
        match = re.match(r'^([\d.]+)\s*([KMGTPB]I?B?)$', size_str)
        
        if not match:
            raise ValueError(
                f"Invalid memory size: '{size_str}'. "
                f"Examples: 512MB, 1.5GB, 100KB, 2TB"
            )
        
        value_str, unit = match.groups()
        value = float(value_str)
        
        # Get multiplier
        if unit in self.UNITS:
            multiplier = self.UNITS[unit]
        else:
            valid_units = ', '.join(sorted(set(
                u for u in self.UNITS.keys() 
                if not u.endswith('IB')
            )))
            raise ValueError(
                f"Unknown unit: '{unit}'. "
                f"Valid units: {valid_units}"
            )
        
        return int(value * multiplier)
    
    # Convenient properties for conversion
    @property
    def kb(self) -> float:
        """Size in kilobytes"""
        return self.bytes / 1024
    
    @property
    def mb(self) -> float:
        """Size in megabytes"""
        return self.bytes / (1024 ** 2)
    
    @property
    def gb(self) -> float:
        """Size in gigabytes"""
        return self.bytes / (1024 ** 3)
    
    @property
    def tb(self) -> float:
        """Size in terabytes"""
        return self.bytes / (1024 ** 4)
    
    def __str__(self) -> str:
        """Format as human-readable string"""
        if self.bytes < 1024:
            return f"{self.bytes}B"
        elif self.bytes < 1024 ** 2:
            return f"{self.bytes / 1024:.1f}KB"
        elif self.bytes < 1024 ** 3:
            return f"{self.bytes / (1024 ** 2):.1f}MB"
        elif self.bytes < 1024 ** 4:
            return f"{self.bytes / (1024 ** 3):.2f}GB"
        else:
            return f"{self.bytes / (1024 ** 4):.3f}TB"
    
    def __repr__(self) -> str:
        return f"MemorySize('{self}')"
    
    # Comparison operators
    def __eq__(self, other):
        if isinstance(other, MemorySize):
            return self.bytes == other.bytes
        return self.bytes == other
    
    def __ne__(self, other):
        return not self.__eq__(other)
    
    def __lt__(self, other):
        if isinstance(other, MemorySize):
            return self.bytes < other.bytes
        return self.bytes < other
    
    def __le__(self, other):
        if isinstance(other, MemorySize):
            return self.bytes <= other.bytes
        return self.bytes <= other
    
    def __gt__(self, other):
        if isinstance(other, MemorySize):
            return self.bytes > other.bytes
        return self.bytes > other
    
    def __ge__(self, other):
        if isinstance(other, MemorySize):
            return self.bytes >= other.bytes
        return self.bytes >= other
    
    # Arithmetic operators
    def __add__(self, other):
        if isinstance(other, MemorySize):
            return MemorySize(self.bytes + other.bytes)
        return MemorySize(self.bytes + other)
    
    def __radd__(self, other):
        return self.__add__(other)
    
    def __sub__(self, other):
        if isinstance(other, MemorySize):
            return MemorySize(self.bytes - other.bytes)
        return MemorySize(self.bytes - other)
    
    def __rsub__(self, other):
        if isinstance(other, MemorySize):
            return MemorySize(other.bytes - self.bytes)
        return MemorySize(other - self.bytes)
    
    def __mul__(self, factor):
        return MemorySize(int(self.bytes * factor))
    
    def __rmul__(self, factor):
        return self.__mul__(factor)
    
    def __truediv__(self, divisor):
        if isinstance(divisor, MemorySize):
            return self.bytes / divisor.bytes
        return MemorySize(int(self.bytes / divisor))
    
    def __floordiv__(self, divisor):
        if isinstance(divisor, MemorySize):
            return self.bytes // divisor.bytes
        return MemorySize(self.bytes // divisor)
    
    def __int__(self):
        return self.bytes
    
    def __float__(self):
        return float(self.bytes)
    
    def __hash__(self):
        return hash(self.bytes)


# Test function
def test_memory_size():
    """Test MemorySize functionality"""
    
    print("Testing MemorySize...")
    
    # Parsing
    assert MemorySize('512MB').bytes == 536_870_912, "512MB parsing failed"
    assert MemorySize('1GB').bytes == 1_073_741_824, "1GB parsing failed"
    assert MemorySize('1.5GB').mb == 1536, "1.5GB parsing failed"
    assert MemorySize('100 MB').bytes == 104_857_600, "Spaced parsing failed"
    
    # Case insensitive
    assert MemorySize('512mb').bytes == MemorySize('512MB').bytes, "Case sensitivity failed"
    assert MemorySize('1gb').bytes == MemorySize('1GB').bytes, "Case sensitivity failed"
    
    # Formatting
    assert str(MemorySize('512MB')) == '512.0MB', "Formatting failed"
    assert str(MemorySize('1024MB')) == '1.00GB', "GB formatting failed"
    assert str(MemorySize(1023)) == '1023B', "Bytes formatting failed"
    
    # Comparisons
    assert MemorySize('1GB') > MemorySize('512MB'), "Comparison failed"
    assert MemorySize('1024MB') == MemorySize('1GB'), "Equality failed"
    assert MemorySize('256MB') < MemorySize('1GB'), "Less than failed"
    
    # Arithmetic
    size = MemorySize('512MB') + MemorySize('512MB')
    assert size == MemorySize('1GB'), "Addition failed"
    
    half = MemorySize('1GB') / 2
    assert half == MemorySize('512MB'), "Division failed"
    
    double = MemorySize('512MB') * 2
    assert double == MemorySize('1GB'), "Multiplication failed"
    
    diff = MemorySize('1GB') - MemorySize('256MB')
    assert diff == MemorySize('768MB'), "Subtraction failed"
    
    # Properties
    size = MemorySize('1GB')
    assert size.mb == 1024, "MB property failed"
    assert size.gb == 1, "GB property failed"
    assert size.kb == 1024 * 1024, "KB property failed"
    
    print("✓ All MemorySize tests passed!")


if __name__ == "__main__":
    test_memory_size()
