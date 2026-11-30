import re, requests
from datetime import date, timedelta
class ProviderError(RuntimeError): pass
TWELVE="https://api.twelvedata.com/time_series"
MARKETAUX="https://api.marketaux.com/v1/news/all"
FINNHUB="https://finnhub.io/api/v1/calendar/economic"

def request_json(url,params):
    try:
        r=requests.get(url,params=params,timeout=(5,20)); r.raise_for_status(); d=r.json()
    except requests.RequestException as e: raise ProviderError(f"Data provider request failed: {e}") from e
    except ValueError as e: raise ProviderError("Provider returned invalid JSON.") from e
    if isinstance(d,dict) and (d.get("status")=="error" or d.get("code") in (400,401,403,429)):
        raise ProviderError(d.get("message","Provider rejected the request."))
    return d

def get_candles(symbol,key,interval="15min",outputsize=150):
    if not key: raise ProviderError("Set TWELVE_DATA_KEY in .env to enable market quotes.")
    d=request_json(TWELVE,{"symbol":symbol,"interval":interval,"outputsize":outputsize,"apikey":key,"timezone":"UTC"})
    if "values" not in d: raise ProviderError(d.get("message","No candle data returned."))
    out=[]
    for r in reversed(d["values"]):
        try: out.append({k:float(r[k]) for k in ("open","high","low","close")} | {"datetime":r["datetime"],"volume":float(r.get("volume") or 0)})
        except (ValueError,TypeError,KeyError): continue
    if not out: raise ProviderError("No valid candles were returned.")
    return out

def sma(values,n):
    out=[]; s=0
    for i,v in enumerate(values):
        s+=v
        if i>=n:s-=values[i-n]
        out.append(s/n if i>=n-1 else None)
    return out

def rsi(values,n=14):
    out=[None]*len(values)
    if len(values)<=n:return out
    changes=[values[i]-values[i-1] for i in range(1,len(values))]
    gains=[max(x,0) for x in changes]; losses=[max(-x,0) for x in changes]
    ag=sum(gains[:n])/n; al=sum(losses[:n])/n
    def score(g,l): return 100-100/(1+g/l) if l else (100 if g else 50)
    out[n]=score(ag,al)
    for i in range(n+1,len(values)):
        ag=(ag*(n-1)+gains[i-1])/n; al=(al*(n-1)+losses[i-1])/n; out[i]=score(ag,al)
    return out

def market_snapshot(symbol,key,interval,news_key):
    candles=get_candles(symbol,key,interval)
    closes=[x["close"] for x in candles]; sma20=sma(closes,20); sma50=sma(closes,50); rsis=rsi(closes)
    n=len(closes); price=closes[-1]; prev=closes[-2] if n>1 else price
    mean=sma20[-1]; variance=sum((v-mean)**2 for v in closes[-20:])/20 if mean is not None else None
    sd=variance**.5 if variance is not None else None
    bb={"upper":mean+2*sd,"middle":mean,"lower":mean-2*sd} if mean is not None else None
    ema12=ema(closes,12); ema26=ema(closes,26)
    macd=[(a-b if a is not None and b is not None else None) for a,b in zip(ema12,ema26)]
    signal_values=ema([x for x in macd if x is not None],9)
    macd_signal=[None]*(len(macd)-len(signal_values))+signal_values
    tech="bullish" if sma20[-1] and sma50[-1] and sma20[-1]>sma50[-1] else "bearish" if sma20[-1] and sma50[-1] and sma20[-1]<sma50[-1] else "neutral"
    news=[]; sentiment=None; news_signal="unavailable"; news_error=None
    if news_key:
        try:
            base=symbol.split("/")[0]
            d=request_json(MARKETAUX,{"search":base,"language":"en","limit":8,"api_token":news_key})
            news=d.get("data",[])
            scores=[e.get("sentiment_score") for a in news for e in a.get("entities",[]) if isinstance(e.get("sentiment_score"),(int,float))]
            sentiment=sum(scores)/len(scores) if scores else None
            news_signal="bullish" if sentiment is not None and sentiment>.15 else "bearish" if sentiment is not None and sentiment<-.15 else "neutral"
            news=[{"title":a.get("title"),"source":a.get("source"),"url":a.get("url"),"published_at":a.get("published_at")} for a in news]
        except ProviderError as e: news_error=str(e)
    composite="BUY" if tech=="bullish" and news_signal!="bearish" else "SELL" if tech=="bearish" and news_signal!="bullish" else "HOLD"
    return {"symbol":symbol,"interval":interval,"price":price,"change":price-prev,"change_pct":(price-prev)/prev*100 if prev else 0,
      "sma20":sma20[-1],"sma50":sma50[-1],"rsi14":rsis[-1],"macd":macd[-1],"macd_signal":macd_signal[-1],
      "bollinger":bb,"tech_signal":tech,"news_signal":news_signal,"news_sentiment":sentiment,"news":news,"news_error":news_error,
      "composite":composite,"candles":candles,"sma20_series":sma20,"sma50_series":sma50,"rsi_series":rsis,
      "macd_series":macd,"macd_signal_series":macd_signal}

def ema(values,n):
    out=[]; k=2/(n+1); prev=None
    for v in values:
        if v is None: out.append(None); continue
        prev=v if prev is None else v*k+prev*(1-k); out.append(prev)
    return out

def economic_calendar(key):
    if not key: raise ProviderError("Set FINNHUB_API_KEY in .env to enable the economic calendar.")
    today=date.today()
    d=request_json(FINNHUB,{"from":today.isoformat(),"to":(today+timedelta(days=7)).isoformat(),"token":key})
    return d.get("economicCalendar",[])
