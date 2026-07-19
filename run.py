import os
import sys
import subprocess

def main():
    # Mendapatkan path absolut direktori proyek
    root_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Path ke Python milik virtual environment (.venv)
    if sys.platform == 'win32':
        venv_python = os.path.join(root_dir, '.venv', 'Scripts', 'python.exe')
    else:
        venv_python = os.path.join(root_dir, '.venv', 'bin', 'python')
        
    if not os.path.exists(venv_python):
        print(f"Error: Virtual environment python tidak ditemukan di: {venv_python}")
        print("Silakan pastikan folder '.venv' ada dan setup sudah dilakukan.")
        sys.exit(1)

    # Deteksi apakah kita sudah berjalan di dalam virtual environment (.venv)
    is_venv = (
        sys.prefix != sys.base_prefix 
        or os.path.abspath(sys.executable).lower() == os.path.abspath(venv_python).lower()
    )
    
    if not is_venv:
        # Panggil ulang script ini menggunakan Python dari virtual environment
        cmd = [venv_python, __file__] + sys.argv[1:]
        sys.exit(subprocess.call(cmd))
    
    # Jika sudah di dalam venv, import library dan jalankan aplikasi
    try:
        from app.core.config import settings
        import uvicorn
    except ImportError as e:
        print(f"Error saat mengimpor library: {e}")
        print("Pastikan semua package di requirements.txt sudah terinstall di dalam .venv.")
        sys.exit(1)
        
    print(f"Memulai {settings.app_name} di http://{settings.host}:{settings.port} ...")
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)

if __name__ == '__main__':
    main()
