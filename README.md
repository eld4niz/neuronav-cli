# NeuroNav - RTAB-Map CLI Tool

A command-line interface for running RTAB-Map SLAM with RealSense and OAK-D Pro cameras.

## Features

- 🎥 Support for Intel RealSense D435i/D455 cameras
- 📷 Support for OAK-D Pro cameras
- 🚀 Easy setup with `neuronav init`
- 🗺️ Real-time 3D mapping and localization
- 🐳 Docker support for easy deployment

## Installation

### Using pip

```bash
pip install -e .
```

### Using Docker

```bash
# Build the Docker image
./docker_build.sh

# Run the Docker container
./docker_run.sh
```

## Quick Start

### 1. Initialize NeuroNav

```bash
neuronav init
```

This will ask you about your camera configuration and save it for future use.

### 2. Run RTAB-Map

```bash
neuronav run
```

This will launch RTAB-Map with your configured camera.

### Additional Commands

```bash
# Check current configuration
neuronav status

# Run with database reset
neuronav run --reset

# Record pose data to JSON file
neuronav record-pose                    # Record continuously to pose.json
neuronav record-pose -o my_poses.json   # Custom output file
neuronav record-pose -d 60              # Record for 60 seconds

# Get live pose data (run in separate terminal)
neuronav get-pose                       # Show live pose updates
neuronav get-pose --json                # Output single pose as JSON
neuronav get-pose -r 10                 # Update at 10 Hz

# Show help
neuronav --help
```

### Working with Multiple Terminals

The NeuroNav CLI is designed to work across multiple terminals:

1. **Terminal 1**: Run RTAB-Map
   ```bash
   neuronav run
   ```

2. **Terminal 2**: Monitor or record poses
   ```bash
   # Get live pose data
   neuronav get-pose
   
   # Or record poses to file
   neuronav record-pose
   ```

This allows you to access pose data without interrupting the SLAM process.

## Camera Support

### Intel RealSense
- D435i (with IMU)
- D455
- D415

### OAK-D Pro
- OAK-D Pro
- OAK-D Pro W

## Requirements

- ROS2 Humble
- Python 3.8+
- Camera-specific drivers:
  - RealSense: `ros-humble-realsense2-camera`
  - OAK-D Pro: `depthai-ros`

## Configuration

Configuration is stored in `~/.neuronav/config.json` after running `neuronav init`.

## License

MIT License
