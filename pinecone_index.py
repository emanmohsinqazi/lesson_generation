from pinecone import Pinecone

# Your API key
PINECONE_API_KEY = "pcsk_2yQE9L_4a5iW4yK1tYLQQ5dbHpxNPXT12nMMUiWU4Mwnz5YQDsMiRvughYQCEBH6P6p4NW"

# Initialize client
pc = Pinecone(api_key=PINECONE_API_KEY)

index_name = "structural-learning-curriculum"

# Check if the index exists before deleting
indexes = pc.list_indexes()

if any(idx.name == index_name for idx in indexes):
    pc.delete_index(index_name)
    print(f"✅ Index '{index_name}' has been deleted.")
else:
    print(f"❌ Index '{index_name}' does not exist.")
