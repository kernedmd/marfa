import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def resolve(name, mode="read"):
    if "/" in name:
        return name.replace("\\", "/")
    
    if mode == "write":
        parent_dir = os.path.basename(os.path.dirname(name))
        if parent_dir not in ["customtools", "data", "journal"]:
            raise PermissionError(f"Write access not allowed to {parent_dir}")
    
    candidates = []
    for root, dirs, files in os.walk(BASE_DIR, topdown=True):
        if any(d in dirs for d in [".git", "__pycache__", "venv", ".venv", "models", "node_modules"]):
            dirs[:] = [d for d in dirs if d not in [".git", "__pycache__", "venv", ".venv", "models", "node_modules"]]
            continue
        for file in files:
            if file.lower() == name.lower():
                candidates.append(os.path.join(root, file))
    
    if len(candidates) == 1:
        return os.path.relpath(candidates[0], start=BASE_DIR).replace("\\", "/")
    elif len(candidates) > 1:
        raise ValueError(f"Multiple candidates found: {candidates}")
    else:
        raise FileNotFoundError(f"File not found: {name}")

if __name__ == '__main__':
    print(resolve("example.txt"))  # Пример вызова функции
    print(resolve("customtools/config.py", mode="write"))  # Пример вызова функции с mode="write"
    print(resolve("nonexistent.txt"))  # Пример вызова функции, который вызовет FileNotFoundError
    print(resolve("data/data.txt"))  # Пример вызова функции, который вызовет ValueError
