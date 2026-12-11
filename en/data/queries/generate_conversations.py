"""Generates conversations.json: twenty two-turn conversations taken from the
two-department queries of queries.json. The customer introduces themselves and
gives the key detail (their name, the order, the bike) in the first turn, to one
department, and asks the question with an exact answer in the second, which is
for another. The correct answer is that of the original query.
Usage: python generate_conversations.py
"""
import json
from pathlib import Path

HERE = Path(__file__).parent

CONVERSATIONS = [
    ("C27", "customer_service", "Hi, this is Laura Green. Can you tell me what day you delivered the City 5 from order NC-10482?",
     "repair_shop", "Thanks. I want to do its first basic tune-up and have the shift cable replaced while I'm at it. How much do I pay?"),
    ("C28", "customer_service", "Hi, this is Laura Green, the one with the City 5 from order NC-10482. Is it still under warranty?",
     "repair_shop", "Great. Instead of the basic tune-up, I want to give it a full tune-up now and replace both tires. How much do I pay?"),
    ("C29", "customer_service", "This is James Scott. How is my order NC-11302 coming along?",
     "sales", "And on what date are you getting a restock of that bike in my size?"),
    ("C30", "customer_service", "This is Oscar Vance. Which lock did I order in order NC-11033?",
     "sales", "I want to swap it for the Folding Lock. How many more dollars do I have to pay?"),
    ("C31", "repair_shop", "This is Lucy Rivers. I'm leaving my Mountain 29 with you for a full tune-up and to replace both tires. How much is it?",
     "sales", "And while I'm here, I'm buying the Trail Helmet. How much do I pay in total, for everything?"),
    ("C32", "customer_service", "This is James Scott. Which bike did I order in order NC-11302, and in what size?",
     "sales", "If I cancel that order and buy the Mountain 29 Pro in the same size instead, how many more dollars do I have to pay?"),
    ("C33", "customer_service", "This is Sarah Miller. I'm returning the jersey from order NC-10990 because it's too small for me. When will you refund my money?",
     "sales", "If I order the same jersey in size L today, how much do you charge me for shipping?"),
    ("C34", "customer_service", "This is Marina Baez. Can you tell me what I bought in order NC-11455?",
     "sales", "I think you charged me the wrong shipping on that order. How much should I have paid for shipping?"),
    ("C35", "customer_service", "This is Ellen Martin. Can you confirm which city you ship my orders to?",
     "sales", "I want the City Helmet in size L and the Front Light 800, shipped to my city. How much do I pay in total with shipping?"),
    ("C36", "customer_service", "This is Marina Baez. Do I have any open orders with you?",
     "sales", "I want to buy the Folding Lock and have it shipped to my home. How much do I pay in total with shipping?"),
    ("C37", "customer_service", "This is Carol Dixon. Do you do home pickups for the repair shop?",
     "repair_shop", "I want you to pick up the Classic Cruiser at my home for a full tune-up and to replace the chain, which is 9-speed. How much do I pay in total?"),
    ("C38", "customer_service", "This is Paul Fisher. Which bike did I buy from you?",
     "repair_shop", "I want a basic tune-up of that bike, and I want you to pick it up at my home. How much do I pay in total?"),
    ("C40", "customer_service", "This is Martha Ingram. The Aero 3 from order NC-11020 turned out too big for me. Can I still exchange it?",
     "sales", "And do you have stock in size 56? Answer yes only if I can exchange it and there is also stock."),
    ("C41", "customer_service", "This is Laura Green. Has my order NC-11460 been paid?",
     "sales", "If I add the Radar Rear Light to it, how much will I pay in total for the order with shipping?"),
    ("C42", "customer_service", "This is Ralph Owens. Can you ship orders to my home?",
     "sales", "I want to buy the Touring Panniers 40 and the Universal Rack and have them shipped to my home. How much do I pay in total with shipping?"),
    ("C43", "customer_service", "This is Anna Price. Do you have my shipping address right?",
     "sales", "I want the City Light Kit shipped to my home. How much do I pay in total with shipping?"),
    ("C44", "customer_service", "This is James Scott. Which city do you have as my shipping address?",
     "sales", "I want to buy the Mountain 29 Pro and the Trail Helmet, shipped to my city. How much do I pay in total with shipping?"),
    ("C59", "business", "This is the City of Gresham. What contract do we have with you?",
     "repair_shop", "One of our bikes needs its chain replaced; it's a 9-speed chain. How much does it cost us, including tax?"),
    ("C60", "business", "This is Rose City Couriers. Which bikes do we have with you?",
     "repair_shop", "One of our E-Cargo bikes had a crash and both wheels need truing. How much do you charge us, before tax?"),
    ("C61", "rentals", "I rented a city bike and didn't take the insurance. Just out of curiosity, what does the insurance cover?",
     "repair_shop", "Well, I got a flat: the inner tube needs replacing. How much do you charge me for the repair?"),
]

if __name__ == "__main__":
    source = {c["id"]: c for c in json.loads((HERE / "queries.json").read_text(encoding="utf-8"))}
    output = [{"id": f"V{i:02d}", "query": c, "answer": source[c]["answer"],
               "turns": [{"department": d1, "message": m1},
                         {"department": d2, "message": m2}]}
              for i, (c, d1, m1, d2, m2) in enumerate(CONVERSATIONS, 1)]
    for s in output:   # the two departments are those of the original query
        assert {t["department"] for t in s["turns"]} == set(source[s["query"]]["departments"]), s["id"]
    (HERE / "conversations.json").write_text(json.dumps(output, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    print(len(output), "conversations")
