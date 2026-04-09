"""
SpreadIQ Data Proxy — permanent deployment on Render
Uses yfinance to fetch Yahoo Finance data server-side.
"""
import os, json, math
from flask import Flask, jsonify, request, Response
from flask_cors import CORS
import yfinance as yf
import numpy as np

app = Flask(__name__)
CORS(app)  # Allow all origins

def safe_float(v, d=0.0):
    try:
        f = float(v)
        return d if (math.isnan(f) or math.isinf(f)) else round(f, 6)
    except:
        return d

def safe_int(v, d=0):
    try:
        f = float(v)
        return d if (math.isnan(f) or math.isinf(f)) else int(f)
    except:
        return d

@app.route('/')
def index():
    return jsonify({'service': 'SpreadIQ Proxy', 'status': 'ok'})

@app.route('/health')
def health():
    return jsonify({'status': 'ok', 'engine': 'yfinance'})

@app.route('/chart/<ticker>')
def chart(ticker):
    try:
        t = yf.Ticker(ticker.upper())
        hist = t.history(period='65d', interval='1d')
        if hist.empty:
            return jsonify({'error': f'No data for {ticker}'}), 404
        info = t.fast_info
        closes  = [safe_float(v) for v in hist['Close'].tolist()]
        opens   = [safe_float(v) for v in hist['Open'].tolist()]
        highs   = [safe_float(v) for v in hist['High'].tolist()]
        lows    = [safe_float(v) for v in hist['Low'].tolist()]
        volumes = [safe_int(v)   for v in hist['Volume'].tolist()]
        timestamps = [int(ts.timestamp()) for ts in hist.index.tolist()]
        return jsonify({
            'currentPrice': safe_float(info.last_price),
            'prevClose':    safe_float(info.previous_close),
            'timestamps':   timestamps,
            'closes':       closes,
            'opens':        opens,
            'highs':        highs,
            'lows':         lows,
            'volumes':      volumes,
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/options/<ticker>')
def options(ticker):
    try:
        t = yf.Ticker(ticker.upper())
        spot = safe_float(t.fast_info.last_price)
        expirations = list(t.options)
        import datetime
        def to_ts(d):
            return int(datetime.datetime.strptime(d, '%Y-%m-%d').timestamp())
        return jsonify({
            'spot': spot,
            'expirationDates': [to_ts(d) for d in expirations],
            'expirationStrings': expirations,
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/options/<ticker>/<expiry>')
def options_chain(ticker, expiry):
    try:
        t = yf.Ticker(ticker.upper())
        chain = t.option_chain(expiry)
        def serialize(df):
            rows = []
            for _, r in df.iterrows():
                rows.append({
                    'strike':            safe_float(r.get('strike')),
                    'lastPrice':         safe_float(r.get('lastPrice')),
                    'bid':               safe_float(r.get('bid')),
                    'ask':               safe_float(r.get('ask')),
                    'volume':            safe_int(r.get('volume')),
                    'openInterest':      safe_int(r.get('openInterest')),
                    'impliedVolatility': safe_float(r.get('impliedVolatility')),
                    'inTheMoney':        bool(r.get('inTheMoney', False)),
                    'contractSymbol':    str(r.get('contractSymbol', '')),
                })
            return rows
        return jsonify({
            'calls': serialize(chain.calls),
            'puts':  serialize(chain.puts),
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port)
