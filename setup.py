from setuptools import setup, find_packages

with open("requirements.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="doc-sync",
    version="0.1.0",
    author="Automated Documentation Sync Team",
    description="CLI tool to automatically sync documentation between GitHub repositories",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/tharakrag-max/automated-documentation-sync",
    packages=find_packages(),
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.8",
    install_requires=[
        "PyGithub>=2.1.1",
        "PyYAML>=6.0.1",
        "GitPython>=3.1.40",
        "requests>=2.31.0",
        "colorama>=0.4.6",
    ],
    entry_points={
        "console_scripts": [
            "doc-sync=doc_sync.cli:main",
        ],
    },
)
