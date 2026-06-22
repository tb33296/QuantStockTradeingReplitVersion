import subprocess

def main():
    print("Hello from repl-nix-workspace!")
    subprocess.run(["python", "trading_platform/main.py"])

if __name__ == "__main__":
    main()
