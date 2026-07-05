"""通知发送模块。

封装邮件等通知渠道的发送、日志、重发能力。
一期仅包含邮件发送，未来可扩展 IM、短信、Webhook 等子模块。

设计要点：
    - 借助 SDK ``basic_tool.email`` 的 SmtpSender / DryRunSender 真实/测试发送
    - 所有发送动作落库 ``notification_email_logs``，支持审计与重发
    - 与 crownflow/metrics 一致：表前缀 ``notification_``、JWT 鉴权、无 FK
"""

from app.modules.notification.api import emails_router

__all__ = ["emails_router"]
