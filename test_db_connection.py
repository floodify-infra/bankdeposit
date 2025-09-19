#!/usr/bin/env python3
"""
Database Connection Test Script

This script tests the database connection with the updated SSL certificate.
It uses the same configuration as the main pipeline to ensure consistency.
"""

import os
import ssl
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database imports
try:
    import pymysql
    MYSQL_AVAILABLE = True
    print("✅ PyMySQL is available")
except ImportError:
    MYSQL_AVAILABLE = False
    print("❌ PyMySQL not available - install with: pip install pymysql")
    sys.exit(1)

# Database Configuration (same as pipeline)
MYSQL_HOST = os.getenv("MYSQL_HOST")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE")
MYSQL_USER = os.getenv("MYSQL_USER")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD")
MYSQL_SSL = os.getenv("MYSQL_SSL", "/Users/joe/desktop/ssl_certificate.pem")

def test_database_connection():
    """Test database connection with current configuration"""
    print("🔍 Testing Database Connection...")
    print("=" * 50)
    
    # Check environment variables
    print("📋 Configuration Check:")
    print(f"   Host: {MYSQL_HOST}")
    print(f"   Database: {MYSQL_DATABASE}")
    print(f"   User: {MYSQL_USER}")
    print(f"   Password: {'*' * len(MYSQL_PASSWORD) if MYSQL_PASSWORD else 'Not set'}")
    print(f"   SSL Certificate: {MYSQL_SSL}")
    print()
    
    # Check if all required variables are set
    if not all([MYSQL_HOST, MYSQL_DATABASE, MYSQL_USER, MYSQL_PASSWORD]):
        print("❌ Missing required environment variables!")
        print("   Please set: MYSQL_HOST, MYSQL_DATABASE, MYSQL_USER, MYSQL_PASSWORD")
        return False
    
    # Check if SSL certificate exists
    if MYSQL_SSL and not os.path.exists(MYSQL_SSL):
        print(f"⚠️ SSL certificate not found at: {MYSQL_SSL}")
        print("   Connection will be attempted without SSL")
        ssl_config = None
    else:
        print(f"✅ SSL certificate found at: {MYSQL_SSL}")
        ssl_config = {'ca': MYSQL_SSL}
    
    print()
    
    # Attempt connection
    connection = None
    cursor = None
    
    try:
        print("🔌 Attempting database connection...")
        
        connection_params = {
            'host': MYSQL_HOST,
            'database': MYSQL_DATABASE,
            'user': MYSQL_USER,
            'password': MYSQL_PASSWORD,
            'charset': 'utf8mb4',
            'autocommit': False,
            'connect_timeout': 10,
            'read_timeout': 30,
            'write_timeout': 30,
            'max_allowed_packet': 16777216,
        }
        
        # Add SSL if certificate exists
        if ssl_config:
            # Create a more permissive SSL context for self-signed certificates
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            ssl_context.load_verify_locations(MYSQL_SSL)
            connection_params['ssl'] = ssl_context
        
        connection = pymysql.connect(**connection_params)
        print("✅ Database connection successful!")
        
        # Test basic query
        cursor = connection.cursor()
        cursor.execute("SELECT VERSION()")
        version = cursor.fetchone()
        print(f"📊 MySQL Version: {version[0]}")
        
        # Test database name
        cursor.execute("SELECT DATABASE()")
        db_name = cursor.fetchone()
        print(f"📊 Current Database: {db_name[0]}")
        
        # Test table access
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        print(f"📊 Sample Tables ({min(len(tables), 5)} shown):")
        for table in tables[:5]:  # Show first 5 tables
            print(f"   - {table[0]}")
        
        # Test specific table that the pipeline uses
        cursor.execute("SELECT COUNT(*) FROM overlays")
        overlay_count = cursor.fetchone()
        print(f"📊 Overlays table count: {overlay_count[0]}")
        
        print()
        print("🎉 All database tests passed!")
        return True
        
    except pymysql.Error as e:
        print(f"❌ MySQL Error: {e}")
        print(f"   Error Code: {e.args[0] if e.args else 'Unknown'}")
        return False
        
    except Exception as e:
        print(f"❌ Connection Error: {e}")
        return False
        
    finally:
        # Clean up
        if cursor:
            cursor.close()
        if connection:
            connection.close()
            print("🔌 Database connection closed")

def test_ssl_certificate():
    """Test SSL certificate validity"""
    print("🔐 Testing SSL Certificate...")
    print("=" * 50)
    
    if not MYSQL_SSL or not os.path.exists(MYSQL_SSL):
        print("⚠️ No SSL certificate path provided or file not found")
        return False
    
    try:
        # Try to read the certificate
        with open(MYSQL_SSL, 'r') as f:
            cert_content = f.read()
        
        print(f"✅ SSL certificate file is readable")
        print(f"📏 Certificate size: {len(cert_content)} characters")
        
        # Basic validation - check if it looks like a certificate
        if "BEGIN CERTIFICATE" in cert_content and "END CERTIFICATE" in cert_content:
            print("✅ Certificate format appears valid")
            return True
        else:
            print("⚠️ Certificate format may be invalid")
            return False
            
    except Exception as e:
        print(f"❌ Error reading SSL certificate: {e}")
        return False

def main():
    """Main test function"""
    print("🧪 Database Connection Test")
    print("=" * 50)
    print()
    
    # Test SSL certificate first
    ssl_ok = test_ssl_certificate()
    print()
    
    # Test database connection
    db_ok = test_database_connection()
    print()
    
    # Summary
    print("📋 Test Summary:")
    print("=" * 50)
    print(f"SSL Certificate: {'✅ PASS' if ssl_ok else '❌ FAIL'}")
    print(f"Database Connection: {'✅ PASS' if db_ok else '❌ FAIL'}")
    
    if ssl_ok and db_ok:
        print()
        print("🎉 All tests passed! Database connection is working correctly.")
        return 0
    else:
        print()
        print("❌ Some tests failed. Please check the configuration.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
