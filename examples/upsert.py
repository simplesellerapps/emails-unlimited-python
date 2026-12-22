from emails_unlimited import Client

client = Client()
contact = client.contacts.upsert(
    email="robin@example.org",
    first_name="Robin",
    tags=["trial"],
)
print(contact["id"])
