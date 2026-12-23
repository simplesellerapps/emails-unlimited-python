from emails_unlimited import Client

client = Client()
contact = client.contacts.upsert(
    email="robin@example.org",
    first_name="Robin",
    tags=["trial"],
    properties={
        "plan": "premium", "loyalty_points": 150,
        "is_vip": True, "renewal_date": "2027-12-01",
    },
)
print(contact["id"])
