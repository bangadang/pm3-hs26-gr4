from pymongo import MongoClient


class MongoDatabase:
    def __init__(self, config):
        self._client = MongoClient(config["MONGODB_URI"])
        self.database = self._client[config["MONGODB_DATABASE"]]
        self.amenities = self.database["amenities"]

    def close(self):
        self._client.close()
