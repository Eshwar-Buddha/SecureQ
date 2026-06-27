from setuptools import setup, find_packages


setup(
    name="secureq",
    version="1.0.0",
    description="Multi-agent quantum security system",
    packages=find_packages(exclude=("tests", ".venv")),
    include_package_data=True,
    install_requires=[
        "pennylane>=0.33.0",
        "qiskit>=1.0.0",
        "qiskit-aer>=0.13.0",
        "cryptography>=41.0.0",
        "kyber-py>=1.2.0",
        "numpy>=1.24.0",
        "pandas>=2.0.0",
        "scikit-learn>=1.3.0",
        "fastapi>=0.115.0",
        "uvicorn>=0.32.0",
        "matplotlib>=3.8.0",
        "pytest>=7.4.0",
    ],
)
