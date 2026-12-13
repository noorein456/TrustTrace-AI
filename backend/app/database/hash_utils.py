import hashlib


def calculate_file_hash(file_path: str) -> str:
    """
    Calculate SHA-256 hash of a dataset file.
    """

    sha256_hash = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(4096), b""):
            sha256_hash.update(chunk)

    return sha256_hash.hexdigest()


def verify_file_hash(file_path: str, expected_hash: str) -> bool:
    """
    Verify whether a file matches its recorded hash.
    """

    actual_hash = calculate_file_hash(file_path)

    return actual_hash == expected_hash
