import os
import subprocess
import sys
import time
from threading import Thread
import shutil

def run_backend():
    """Run the FastAPI backend server"""
    print("Starting backend server...")
    if sys.platform == 'win32':
        subprocess.run(["python", "run.py"], check=True)
    else:
        subprocess.run(["python3", "run.py"], check=True)

def run_frontend():
    """Run the Next.js frontend development server"""
    print("Starting frontend server...")
    # Change directory to frontend
    os.chdir("frontend")
    
    # Check if npm is installed
    npm_path = shutil.which("npm")
    if not npm_path:
        print("Error: npm is not installed or not in PATH. Please install Node.js and npm.")
        return
    
    print(f"Found npm at: {npm_path}")
    
    # On Windows, use npm directly
    if sys.platform == 'win32':
        # First, ensure dependencies are installed
        print("Installing frontend dependencies...")
        try:
            subprocess.run([npm_path, "install"], check=True)
            
            # Then run the dev server
            print("Starting frontend dev server...")
            subprocess.run([npm_path, "run", "dev"], check=True)
        except subprocess.CalledProcessError as e:
            print(f"Error running npm command: {str(e)}")
            raise
    else:
        subprocess.run(["npm", "run", "dev"], check=True)

if __name__ == "__main__":
    # Store original directory
    original_dir = os.getcwd()
    
    # Start backend in a separate thread
    backend_thread = Thread(target=run_backend)
    backend_thread.daemon = True
    backend_thread.start()
    
    # Wait for backend to start
    print("Waiting for backend to start...")
    time.sleep(5)
    
    # Start frontend
    try:
        run_frontend()
    except KeyboardInterrupt:
        print("\nShutting down servers...")
        sys.exit(0)
    except Exception as e:
        print(f"Error starting frontend: {str(e)}")
        # Change back to original directory
        os.chdir(original_dir)
        sys.exit(1) 