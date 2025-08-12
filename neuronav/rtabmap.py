#!/usr/bin/env python3
"""
RTAB-Map Launcher for NeuroNav CLI
Supports RealSense and OAK-D Pro cameras
"""

import os
import time
import subprocess
import signal
from typing import List, Optional


class RtabmapLauncher:
    """Launch RTAB-Map with different camera configurations"""
    
    def __init__(self):
        self.processes: List[subprocess.Popen] = []
        self.running = False
        
    def launch_realsense(self, enable_viz: bool = True, reset_db: bool = True):
        """Launch RTAB-Map with RealSense D435i configuration"""
        self.running = True
        
        # Parameters for all nodes
        parameters = [{
            'frame_id': 'camera_link',
            'subscribe_depth': True,
            'subscribe_odom_info': True,
            'approx_sync': False,
            'wait_imu_to_init': True
        }]
        
        # Topic remappings
        remappings = [
            ('imu', '/imu/data'),
            ('rgb/image', '/camera/color/image_raw'),
            ('rgb/camera_info', '/camera/color/camera_info'),
            ('depth/image', '/camera/aligned_depth_to_color/image_raw')
        ]
        
        try:
            # 1. Launch RealSense camera driver
            print("Starting RealSense camera driver...")
            realsense_cmd = [
                'ros2', 'launch', 'realsense2_camera', 'rs_launch.py',
                'camera_namespace:=',
                'enable_gyro:=true',
                'enable_accel:=true',
                'unite_imu_method:=2',
                'align_depth.enable:=true',
                'enable_sync:=true',
                'rgb_camera.profile:=640x360x30',
                'depth_module.emitter_enabled:=1'
            ]
            self.processes.append(subprocess.Popen(realsense_cmd))
            time.sleep(3)  # Wait for camera to initialize
            
            # 2. Launch IMU filter
            print("Starting IMU filter...")
            imu_cmd = [
                'ros2', 'run', 'imu_filter_madgwick', 'imu_filter_madgwick_node',
                '--ros-args',
                '-p', 'use_mag:=false',
                '-p', 'world_frame:=enu',
                '-p', 'publish_tf:=false',
                '-r', 'imu/data_raw:=/camera/imu'
            ]
            self.processes.append(subprocess.Popen(imu_cmd))
            time.sleep(1)
            
            # 3. Launch RGBD odometry
            print("Starting RGBD odometry...")
            odom_cmd = self._build_node_command('rtabmap_odom', 'rgbd_odometry', parameters, remappings)
            self.processes.append(subprocess.Popen(odom_cmd))
            time.sleep(2)
            
            # 4. Launch RTAB-Map SLAM
            print("Starting RTAB-Map SLAM...")
            slam_cmd = self._build_node_command('rtabmap_slam', 'rtabmap', parameters, remappings)
            if reset_db:
                slam_cmd.append('-d')  # Delete database on start
            self.processes.append(subprocess.Popen(slam_cmd))
            time.sleep(2)
            
            # 5. Launch visualization if enabled
            if enable_viz:
                print("Starting RTAB-Map visualization...")
                viz_cmd = self._build_node_command('rtabmap_viz', 'rtabmap_viz', parameters, remappings)
                self.processes.append(subprocess.Popen(viz_cmd))
            
            print("\n✅ RTAB-Map is running with RealSense camera")
            print("Press Ctrl+C to stop\n")
            
            # Keep running
            while self.running:
                time.sleep(1)
                # Check if any process has died
                for proc in self.processes:
                    if proc.poll() is not None:
                        print(f"⚠️  Process terminated with code {proc.returncode}")
                        
        except Exception as e:
            print(f"❌ Error: {e}")
            self.stop()
            raise
    
    def launch_oak_d_pro(self, enable_viz: bool = True, reset_db: bool = True):
        """Launch RTAB-Map with OAK-D Pro configuration"""
        self.running = True
        
        # Parameters for all nodes
        parameters = [{
            'frame_id': 'oak-d-base-frame',
            'subscribe_rgbd': True,
            'subscribe_odom_info': True,
            'approx_sync': False,
            'wait_imu_to_init': True
        }]
        
        # Topic remappings for odometry and SLAM
        remappings = [('imu', '/imu/data')]
        
        # Sync node remappings
        sync_remappings = [
            ('rgb/image', '/right/image_rect'),
            ('rgb/camera_info', '/right/camera_info'),
            ('depth/image', '/stereo/depth')
        ]
        
        try:
            # 1. Launch OAK-D Pro camera driver
            print("Starting OAK-D Pro camera driver...")
            oak_cmd = [
                'ros2', 'launch', 'depthai_examples', 'stereo_inertial_node.launch.py',
                'depth_aligned:=false',
                'enableRviz:=false',
                'monoResolution:=400p'
            ]
            self.processes.append(subprocess.Popen(oak_cmd))
            time.sleep(3)  # Wait for camera to initialize
            
            # 2. Launch RGBD sync node
            print("Starting RGBD sync...")
            sync_cmd = self._build_node_command('rtabmap_sync', 'rgbd_sync', parameters, sync_remappings)
            self.processes.append(subprocess.Popen(sync_cmd))
            time.sleep(1)
            
            # 3. Launch IMU filter
            print("Starting IMU filter...")
            imu_cmd = [
                'ros2', 'run', 'imu_filter_madgwick', 'imu_filter_madgwick_node',
                '--ros-args',
                '-p', 'use_mag:=false',
                '-p', 'world_frame:=enu',
                '-p', 'publish_tf:=false',
                '-r', 'imu/data_raw:=/imu'
            ]
            self.processes.append(subprocess.Popen(imu_cmd))
            time.sleep(1)
            
            # 4. Launch RGBD odometry
            print("Starting RGBD odometry...")
            odom_cmd = self._build_node_command('rtabmap_odom', 'rgbd_odometry', parameters, remappings)
            self.processes.append(subprocess.Popen(odom_cmd))
            time.sleep(2)
            
            # 5. Launch RTAB-Map SLAM
            print("Starting RTAB-Map SLAM...")
            slam_cmd = self._build_node_command('rtabmap_slam', 'rtabmap', parameters, remappings)
            if reset_db:
                slam_cmd.append('-d')  # Delete database on start
            self.processes.append(subprocess.Popen(slam_cmd))
            time.sleep(2)
            
            # 6. Launch visualization if enabled
            if enable_viz:
                print("Starting RTAB-Map visualization...")
                viz_cmd = self._build_node_command('rtabmap_viz', 'rtabmap_viz', parameters, remappings)
                self.processes.append(subprocess.Popen(viz_cmd))
            
            print("\n✅ RTAB-Map is running with OAK-D Pro camera")
            print("Press Ctrl+C to stop\n")
            
            # Keep running
            while self.running:
                time.sleep(1)
                # Check if any process has died
                for proc in self.processes:
                    if proc.poll() is not None:
                        print(f"⚠️  Process terminated with code {proc.returncode}")
                        
        except Exception as e:
            print(f"❌ Error: {e}")
            self.stop()
            raise
    
    def _build_node_command(self, package: str, executable: str, parameters: list, remappings: list) -> list:
        """Build ROS2 node command with parameters and remappings"""
        cmd = ['ros2', 'run', package, executable, '--ros-args']
        
        # Add parameters
        for param_dict in parameters:
            for key, value in param_dict.items():
                if isinstance(value, bool):
                    value = 'true' if value else 'false'
                cmd.extend(['-p', f'{key}:={value}'])
        
        # Add remappings
        for remap in remappings:
            if isinstance(remap, tuple):
                cmd.extend(['-r', f'{remap[0]}:={remap[1]}'])
        
        return cmd
    
    def stop(self):
        """Stop all running processes"""
        self.running = False
        print("\nStopping all processes...")
        
        # Terminate all processes gracefully
        for proc in self.processes:
            if proc.poll() is None:  # Process is still running
                proc.terminate()
        
        # Wait for processes to terminate
        time.sleep(2)
        
        # Force kill if necessary
        for proc in self.processes:
            if proc.poll() is None:
                proc.kill()
        
        self.processes.clear()
        print("All processes stopped")


# For backward compatibility if someone imports Rtabmap
class Rtabmap:
    """Deprecated: Use RtabmapLauncher instead"""
    def __init__(self):
        print("Warning: Rtabmap class is deprecated. Use RtabmapLauncher or the neuronav CLI tool instead.")
        self.launcher = RtabmapLauncher()
    
    def realsense(self):
        """Launch with RealSense camera"""
        self.launcher.launch_realsense()
    
    def oak_d_pro(self):
        """Launch with OAK-D Pro camera"""
        self.launcher.launch_oak_d_pro()
    
    def stop(self):
        """Stop RTAB-Map"""
        self.launcher.stop()
