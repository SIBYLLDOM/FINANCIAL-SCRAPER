import redis
import os

def clear_queue():
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
        r.delete('jobs_queue')
        print("✅ Queue 'jobs_queue' has been cleared!")
    except Exception as e:
        print(f"❌ Error clearing queue: {e}")

if __name__ == "__main__":
    clear_queue()
