#!/usr/bin/env python3
"""
NestCraft Email Marketing Platform
Application entry point
"""

import os
from app import create_app
from app.config import config

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Get environment
env = os.environ.get('FLASK_ENV', 'development')
app_config = config.get(env, config['default'])

# Create application
app = create_app(app_config)

if __name__ == '__main__':
    print("🚀 Starting NestCraft Email Marketing Platform...")
    print(f"🔧 Environment: {env}")
    print(f"🌐 Server: http://127.0.0.1:5000")
    print(f"📚 API Documentation: http://127.0.0.1:5000/docs")
    print(f"🔍 Swagger YAML: http://127.0.0.1:5000/api/swagger.yaml")
    print("=" * 60)
    
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=app_config.DEBUG
    ) 