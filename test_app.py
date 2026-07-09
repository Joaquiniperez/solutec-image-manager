"""Basic tests for Solutec Image Manager."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))


def test_imports():
    """Test that all modules can be imported."""
    print("Testing imports...")
    
    try:
        from src.storage import StorageManager
        print("✅ storage.py")
    except Exception as e:
        print(f"❌ storage.py: {e}")
        return False
    
    try:
        from src.image_processing import ImageProcessor
        print("✅ image_processing.py")
    except Exception as e:
        print(f"❌ image_processing.py: {e}")
        return False
    
    try:
        from src.search_ddg import DDGImageSearcher
        print("✅ search_ddg.py")
    except Exception as e:
        print(f"❌ search_ddg.py: {e}")
        return False
    
    try:
        from src.product_loader import ProductLoader
        print("✅ product_loader.py")
    except Exception as e:
        print(f"❌ product_loader.py: {e}")
        return False
    
    return True


def test_storage():
    """Test storage module."""
    print("\nTesting StorageManager...")
    
    try:
        from src.storage import StorageManager
        
        storage = StorageManager(data_dir="data")
        
        # Test estado
        estado = storage.load_estado()
        print("✅ load_estado()")
        
        # Test caché
        cache = storage.load_cache_busquedas()
        print("✅ load_cache_busquedas()")
        
        # Test candidatos
        cand = storage.load_candidatos()
        print("✅ load_candidatos()")
        
        return True
    except Exception as e:
        print(f"❌ StorageManager: {e}")
        return False


def test_product_loader():
    """Test product loader."""
    print("\nTesting ProductLoader...")
    
    try:
        from src.product_loader import ProductLoader
        
        loader = ProductLoader(csv_path="productos.csv")
        
        products = loader.get_all_products()
        print(f"✅ Loaded {len(products)} products from CSV")
        
        if len(products) > 0:
            first = products[0]
            print(f"   First product: {first['SKU']} - {first['PRODUCTO']}")
        
        return len(products) > 0
    except Exception as e:
        print(f"❌ ProductLoader: {e}")
        return False


def test_image_processor():
    """Test image processor."""
    print("\nTesting ImageProcessor...")
    
    try:
        from src.image_processing import ImageProcessor
        
        processor = ImageProcessor(
            canvas_size=1000,
            mini_size=300,
            min_image_size=300
        )
        print("✅ ImageProcessor initialized")
        
        return True
    except Exception as e:
        print(f"❌ ImageProcessor: {e}")
        return False


def test_search():
    """Test search module."""
    print("\nTesting DDGImageSearcher...")
    
    try:
        from src.search_ddg import DDGImageSearcher
        
        searcher = DDGImageSearcher(max_results=5)
        print("✅ DDGImageSearcher initialized")
        
        # Note: Don't actually search to avoid rate limits in tests
        return True
    except Exception as e:
        print(f"❌ DDGImageSearcher: {e}")
        return False


def test_directories():
    """Test that required directories exist."""
    print("\nTesting directories...")
    
    dirs = [
        Path("data"),
        Path("output"),
        Path("output/imagenes_aprobadas"),
        Path("src"),
    ]
    
    all_ok = True
    for dir_path in dirs:
        if dir_path.exists():
            print(f"✅ {dir_path}/")
        else:
            print(f"❌ {dir_path}/ (crear manualmente)")
            all_ok = False
    
    return all_ok


def main():
    """Run all tests."""
    print("=" * 50)
    print("  Solutec Image Manager - Health Check")
    print("=" * 50)
    
    results = []
    
    # Run tests
    results.append(("Imports", test_imports()))
    results.append(("Directories", test_directories()))
    results.append(("Storage", test_storage()))
    results.append(("ProductLoader", test_product_loader()))
    results.append(("ImageProcessor", test_image_processor()))
    results.append(("Search", test_search()))
    
    # Summary
    print("\n" + "=" * 50)
    print("  Resumen")
    print("=" * 50)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {name}")
    
    all_passed = all(result for _, result in results)
    
    print("\n" + "=" * 50)
    if all_passed:
        print("✅ Todo está bien - ¡Listo para usar!")
        print("\nPara iniciar la aplicación:")
        print("  streamlit run app.py")
    else:
        print("❌ Hay problemas - Revisa los errores arriba")
        print("\nPara ayuda, consulta TROUBLESHOOTING.md")
    print("=" * 50)
    
    return all_passed


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
