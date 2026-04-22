from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

def send_user_notification(user_id, message, level="info"):
    """
    Sends a real-time notification to a specific user group via WebSocket.
    """
    channel_layer = get_channel_layer()
    group_name = f"user_{user_id}"
    
    async_to_sync(channel_layer.group_send)(
        group_name,
        {
            "type": "send_notification",
            "content": {
                "message": str(message),
                "level": level,
            }
        }
    )
