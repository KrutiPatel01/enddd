import requests
r = requests.post(
    "https://description-translate.onrender.com/translate",
    json={"item_name": "A rich and creamy tomato-based curry with tender paneer cubes, mildly spiced.", "target_languages": ["Hindi"]}
)
print(r.encoding)          # check what encoding requests detected
print(r.json())            # let requests auto-decode