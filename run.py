import argparse, threading, webbrowser
import uvicorn

if __name__=="__main__":
    parser=argparse.ArgumentParser(description="CEDRA fictional banking sandbox")
    parser.add_argument("--open",action="store_true",help="Open browser")
    parser.add_argument("--port",type=int,default=8766)
    args=parser.parse_args()
    print(f"CEDRA: http://127.0.0.1:{args.port}  |  API: http://127.0.0.1:{args.port}/docs")
    if args.open:threading.Timer(1.5,lambda:webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    uvicorn.run("backend.main:app",host="127.0.0.1",port=args.port)
