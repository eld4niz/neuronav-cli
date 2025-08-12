from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="neuronav-rtabmap",
    version="0.1.0",
    author="NeuroNav Team",
    author_email="neuronav@example.com",
    description="Easy-to-use SDK for RTAB-Map with ROS2 integration and RealSense support",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/neuronav/rtabmap-sdk",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
    ],
    python_requires=">=3.8",
    install_requires=[
        "pyyaml>=6.0",
        "numpy>=1.20.0",
        "opencv-python>=4.5.0",
        "click>=8.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=6.0",
            "pytest-cov",
            "black",
            "flake8",
            "mypy",
        ],
        "realsense": [
            "pyrealsense2>=2.50.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "neuronav=neuronav.cli:cli",
        ],
    },
    package_data={
        "neuronav": ["configs/*.yaml", "docker/*"],
    },
)
