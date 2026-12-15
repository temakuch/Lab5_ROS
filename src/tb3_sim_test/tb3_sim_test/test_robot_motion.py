import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist, TwistStamped
from nav_msgs.msg import Odometry


class MotionTestNode(Node):
    def __init__(self):
        super().__init__('motion_test_node')
        self.current_x = None
        self.sim_time = None

        self.odom_sub = self.create_subscription(
            Odometry,
            '/odom',
            self._odom_callback,
            10
        )

        cmd_types = []
        discover_deadline = time.time() + 3.0
        while time.time() < discover_deadline:
            rclpy.spin_once(self, timeout_sec=0.1)
            topics = dict(self.get_topic_names_and_types())
            if '/cmd_vel' in topics and topics['/cmd_vel']:
                cmd_types = topics['/cmd_vel']
                break

        self.use_stamped = 'geometry_msgs/msg/TwistStamped' in cmd_types

        if self.use_stamped:
            self.cmd_pub = self.create_publisher(TwistStamped, '/cmd_vel', 10)
            self.get_logger().info('Використовується geometry_msgs/msg/TwistStamped для /cmd_vel')
        else:
            self.cmd_pub = self.create_publisher(Twist, '/cmd_vel', 10)
            self.get_logger().info('Використовується geometry_msgs/msg/Twist для /cmd_vel')

    def _odom_callback(self, msg: Odometry):
        self.current_x = msg.pose.pose.position.x
        stamp = msg.header.stamp
        self.sim_time = stamp.sec + stamp.nanosec * 1e-9

    def _publish_velocity(self, linear_x: float):
        if self.use_stamped:
            msg = TwistStamped()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = 'base_link'
            msg.twist.linear.x = linear_x
            self.cmd_pub.publish(msg)
        else:
            msg = Twist()
            msg.linear.x = linear_x
            self.cmd_pub.publish(msg)

    def run_motion_test(self, target_speed: float = 0.2, duration: float = 3.0, tolerance: float = 0.05):
        # 1. Очікування підключення підписника (/ros_gz_bridge) та перших даних /odom
        deadline = time.time() + 10.0
        while (
            self.current_x is None
            or self.sim_time is None
            or self.cmd_pub.get_subscription_count() == 0
        ):
            rclpy.spin_once(self, timeout_sec=0.05)
            if time.time() > deadline:
                raise TimeoutError('Не вдалося підключитися до /odom або /cmd_vel протягом 10 с!')

        # Пауза для завершення DDS-рукостискання перед фіксацією X_init
        handshake_end = time.time() + 0.2
        while time.time() < handshake_end:
            rclpy.spin_once(self, timeout_sec=0.02)

        x_init = self.current_x
        t_start = self.sim_time
        self.get_logger().info(f'Початкова координата X_init = {x_init:.4f} м (t_sim = {t_start:.2f} с)')

        # 2. Публікація швидкості v = 0.2 м/с протягом 3.0 секунд симуляційного часу
        self.get_logger().info(f'Публікація швидкості v = {target_speed} м/с протягом {duration} с...')
        while (self.sim_time - t_start) < duration:
            self._publish_velocity(target_speed)
            rclpy.spin_once(self, timeout_sec=0.02)

        # Зупинка робота та очікування повної зупинки по інерції
        t_stop = self.sim_time
        while (self.sim_time - t_stop) < 0.5:
            self._publish_velocity(0.0)
            rclpy.spin_once(self, timeout_sec=0.02)

        # 3. Перевірка кінцевої координати з допустимою похибкою ±0.05 м
        x_new = self.current_x
        expected_x = x_init + (target_speed * duration)
        delta_x = x_new - x_init

        self.get_logger().info(
            f'Кінцева координата X_new = {x_new:.4f} м | '
            f'Пройдено dX = {delta_x:.4f} м | Очікувалось = {expected_x:.4f} ± {tolerance} м'
        )

        assert abs(x_new - expected_x) <= tolerance, (
            f'Помилка переміщення! X_new={x_new:.4f}, очікувалось {expected_x:.4f} ± {tolerance}'
        )
        self.get_logger().info('ТЕСТ УСПІШНО ПРОЙДЕНО (PASSED)!')


def test_turtlebot3_linear_motion():
    rclpy.init()
    node = MotionTestNode()
    try:
        node.run_motion_test(target_speed=0.2, duration=3.0, tolerance=0.05)
    finally:
        node.destroy_node()
        rclpy.shutdown()


def main():
    test_turtlebot3_linear_motion()


if __name__ == '__main__':
    main()