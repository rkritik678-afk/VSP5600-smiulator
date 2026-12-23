from setuptools import setup, find_packages

setup(
    name="vsp5600",
    version="1.0.0",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
)
