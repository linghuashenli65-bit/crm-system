import sys
sys.path.insert(0, '.')

try:
    from app.api.main import api_router
    print("=== All registered routes ===")
    for route in api_router.routes:
        if hasattr(route, 'path'):
            print(f"  {route.path}")
except Exception as e:
    print(f"Error importing: {e}")
    import traceback
    traceback.print_exc()
