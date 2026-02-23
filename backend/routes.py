from . import app
import os
import json
import pymongo
from flask import jsonify, request, make_response, abort, url_for
from pymongo import MongoClient
from bson import json_util
from pymongo.errors import OperationFailure
from pymongo.results import InsertOneResult
from bson.objectid import ObjectId
import sys

SITE_ROOT = os.path.realpath(os.path.dirname(__file__))
json_url = os.path.join(SITE_ROOT, "data", "songs.json")
songs_list: list = json.load(open(json_url))

mongodb_service = os.environ.get('MONGODB_SERVICE')
mongodb_username = os.environ.get('MONGODB_USERNAME')
mongodb_password = os.environ.get('MONGODB_PASSWORD')

if mongodb_service == None:
    sys.exit(1)

if mongodb_username and mongodb_password:
    url = f"mongodb://{mongodb_username}:{mongodb_password}@{mongodb_service}"
else:
    url = f"mongodb://{mongodb_service}"

try:
    client = MongoClient(url)
except OperationFailure as e:
    app.logger.error(f"Authentication error: {str(e)}")

db = client.songs
db.songs.drop()
db.songs.insert_many(songs_list)

def parse_json(data):
    return json.loads(json_util.dumps(data))

######################################################################
# HEALTH & COUNT
######################################################################
@app.route("/health", methods=["GET"])
def health():
    return jsonify(dict(status="OK")), 200

@app.route("/count", methods=["GET"])
def count():
    count = db.songs.count_documents({})
    return jsonify(count=count), 200

######################################################################
# GET ALL SONGS
######################################################################
@app.route("/song", methods=["GET"])
def songs():
    results = list(db.songs.find({}))
    return parse_json({"songs": results}), 200

######################################################################
# GET A SONG BY ID
######################################################################
@app.route("/song/<int:id>", methods=["GET"])
def get_song_by_id(id):
    song = db.songs.find_one({"id": id})
    if not song:
        return jsonify({"message": "song with id not found"}), 404
    return parse_json(song), 200

######################################################################
# CREATE A SONG (POST)
######################################################################
@app.route("/song", methods=["POST"])
def create_song():
    # 1. Extract song data from the request body
    new_song = request.get_json()

    # 2. Check if the song id already exists
    existing_song = db.songs.find_one({"id": new_song["id"]})
    if existing_song:
        return jsonify({"Message": f"song with id {new_song['id']} already present"}), 302

    # 3. Insert the new song
    insert_result = db.songs.insert_one(new_song)
    
    # 4. Return the new ObjectId as per lab requirements
    return parse_json({"inserted id": insert_result.inserted_id}), 201

######################################################################
# UPDATE A SONG
######################################################################
@app.route("/song/<int:id>", methods=["PUT"])
def update_song(id):
    """Update a song in the database with the incoming request data"""
    # 1. Extract the new data from the request
    updated_data = request.get_json()

    # 2. Find the existing song
    song = db.songs.find_one({"id": id})

    # 3. If the song does not exist, return 404
    if not song:
        return jsonify({"message": "song not found"}), 404

    # 4. Perform the update using $set
    update_result = db.songs.update_one({"id": id}, {"$set": updated_data})

    # 5. Check if the document was actually modified
    if update_result.modified_count == 0:
        return jsonify({"message": "song found, but nothing updated"}), 200

    # 6. Return the updated document with 201 status
    # We fetch it again to show the updated state
    updated_song = db.songs.find_one({"id": id})
    return parse_json(updated_song), 201

######################################################################
# DELETE A SONG
######################################################################
@app.route("/song/<int:id>", methods=["DELETE"])
def delete_song(id):
    """Delete a song from the database by its ID"""

    # 1. Attempt to delete the song from the database
    delete_result = db.songs.delete_one({"id": id})

    # 2. Check if a document was actually deleted
    if delete_result.deleted_count == 0:
        return jsonify({"message": "song not found"}), 404

    # 3. If deleted_count is 1, return 204 No Content with an empty body
    return "", 204