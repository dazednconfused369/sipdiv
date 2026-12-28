from motor.motor_asyncio import AsyncIOMotorClient

from app.core.config import settings


class MongoDB:
    client: AsyncIOMotorClient = None
    db = None


mongodb = MongoDB()


async def connect_to_mongo():
    mongodb.client = AsyncIOMotorClient(settings.mongo_uri)
    mongodb.db = mongodb.client[settings.mongo_db_name]

    # Helpful indexes
    await mongodb.db.users.create_index("email", unique=True)
    await mongodb.db.portfolios.create_index("user_id")
    await mongodb.db.sip_plans.create_index("user_id")


async def close_mongo_connection():
    if mongodb.client:
        mongodb.client.close()


def get_db():
    return mongodb.db
