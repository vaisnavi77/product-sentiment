from flask import Flask, request, jsonify
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from textblob import TextBlob
from flask_cors import CORS
import psycopg2
from datetime import datetime
import time

app = Flask(__name__)
CORS(app)

# 🔹 PostgreSQL connection
try:
    conn = psycopg2.connect(
        host="db.apxcsuivaowzzchxetkm.supabase.co",
        database="postgres",
        user="postgres",
        password="vaisnavi@123",
        port="5432"
    )
    cursor = conn.cursor()
    print("✅ Connected to PostgreSQL successfully!")

except Exception as e:
    print("❌ Connection failed:", e)

# 🔹 Create table if not exists
create_table_query = """
CREATE TABLE IF NOT EXISTS reviews (
    id SERIAL PRIMARY KEY,
    product_url TEXT NOT NULL,
    review TEXT NOT NULL,
    sentiment VARCHAR(10),
    polarity FLOAT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""
if cursor:
    cursor.execute(create_table_query)
    conn.commit()

# 🔹 Scrape Amazon reviews
def scrape_amazon(url, limit=20):
    chrome_options = Options()
    chrome_options.add_argument("--headless")  # Run Chrome in background
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--no-sandbox")

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=chrome_options
    )

    driver.get(url)
    time.sleep(5)

    elements = driver.find_elements(By.CSS_SELECTOR, ".review-text-content span")
    reviews = [e.text.strip() for e in elements[:limit] if e.text.strip()]

    driver.quit()
    return reviews

# 🔹 Sentiment analysis
def get_sentiment(text):
    score = TextBlob(text).sentiment.polarity
    if score > 0.1:
        return "Positive"
    elif score < -0.1:
        return "Negative"
    return "Neutral"

# 🔹 Analyze reviews endpoint
@app.route("/api/analyze", methods=["POST"])
def analyze():
    data = request.json
    url = data.get("url")

    if not url:
        return jsonify({"error": "Product URL is required"}), 400

    reviews = scrape_amazon(url)
    if not reviews:
        return jsonify({"error": "No reviews found"}), 404

    pos = neu = neg = 0
    final_reviews = []

    for r in reviews:
        sentiment = get_sentiment(r)
        polarity = TextBlob(r).sentiment.polarity

        # Insert into PostgreSQL
        cursor.execute(
            "INSERT INTO reviews (product_url, review, sentiment, polarity) VALUES (%s, %s, %s, %s)",
            (url, r, sentiment, polarity)
        )
        conn.commit()

        final_reviews.append({
            "review": r,
            "sentiment": sentiment,
            "polarity": polarity
        })

        if sentiment == "Positive":
            pos += 1
        elif sentiment == "Negative":
            neg += 1
        else:
            neu += 1

    return jsonify({
        "reviews": final_reviews,
        "positive": pos,
        "neutral": neu,
        "negative": neg,
        "total": len(final_reviews)
    })

# 🔹 Fetch all reviews endpoint
@app.route("/api/reviews", methods=["GET"])
def get_reviews():
    cursor.execute(
        "SELECT product_url, review, sentiment, polarity, created_at FROM reviews ORDER BY id DESC"
    )
    rows = cursor.fetchall()

    reviews = []
    for r in rows:
        reviews.append({
            "product_url": r[0],
            "review": r[1],
            "sentiment": r[2],
            "polarity": r[3],
            "created_at": r[4].strftime("%Y-%m-%d %H:%M:%S")
        })

    return jsonify(reviews)

if __name__ == "__main__":
    app.run(debug=True)
