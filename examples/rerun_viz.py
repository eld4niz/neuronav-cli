import rclpy
from rclpy.node import Node
from sensor_msgs.msg import PointCloud2, Image
import sensor_msgs_py.point_cloud2 as pc2
from cv_bridge import CvBridge
import rerun as rr
import numpy as np

class CloudToRerun(Node):
    def __init__(self):
        super().__init__('cloud_to_rerun')
        self.get_logger().info("Initializing CloudToRerun node")

        # CV Bridge for image conversion
        self.bridge = CvBridge()

        # Subscribe to point cloud topic
        self.subscription_cloud = self.create_subscription(
            PointCloud2,
            '/cloud_map',
            self.pointcloud_callback,
            10
        )
        self.get_logger().info("Subscribed to /cloud_map")

        # Subscribe to image topic
        self.subscription_image = self.create_subscription(
            Image,
            '/right/image_rect',
            self.image_callback,
            10
        )
        self.get_logger().info("Subscribed to /right/image_rect")

        # Initialize Rerun
        rr.init("rtabmap_3d_map_and_image")
        rr.spawn()
        self.get_logger().info("Rerun viewer spawned")

    def pointcloud_callback(self, msg):
        try:
            points = list(pc2.read_points(msg, field_names=("x", "y", "z"), skip_nans=True))
            if not points:
                self.get_logger().warn("Received empty point cloud")
                return

            positions = [ [x, y, z] for x, y, z in points ]
            positions_np = np.array(positions, dtype=np.float32)

            rr.log("/map/cloud", rr.Points3D(positions=positions_np))
            self.get_logger().info(f"Logged point cloud with {len(positions_np)} points")

        except Exception as e:
            self.get_logger().error(f"Failed to process point cloud: {e}")

    def image_callback(self, msg):
        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='passthrough')
            rr.log("/camera/right_image", rr.Image(cv_image))
            self.get_logger().info("Logged right image frame")
        except Exception as e:
            self.get_logger().error(f"Failed to process image: {e}")

def main(args=None):
    rclpy.init(args=args)
    node = CloudToRerun()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Shutting down node")
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
