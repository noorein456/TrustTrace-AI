
import hashlib


def calculate_file_hash(file_path: str) -> str:
    sha256_hash = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(4096), b""):
            sha256_hash.update(chunk)

    return sha256_hash.hexdigest()


def calculate_data_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
