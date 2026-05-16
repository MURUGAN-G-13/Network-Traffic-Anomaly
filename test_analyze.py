import asyncio
import io
from fastapi import UploadFile
from app import analyze_traffic

async def test():
    file_path = 'c:/Users/KGM_MURUGAN/OneDrive/Desktop/trafic/Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv'
    with open(file_path, 'rb') as f:
        file_content = f.read()
    
    # Create a mock UploadFile
    upload_file = UploadFile(filename="Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv", file=io.BytesIO(file_content))
    
    try:
        res = await analyze_traffic(file=upload_file, algorithm="isolation_forest")
        print("KEYS:", res.keys())
        if "error" in res:
            print("ERROR:", res["error"])
        else:
            print("SUCCESS! Summary:", res.get("summary"))
    except Exception as e:
        print("EXCEPTION THROWN:", type(e).__name__, str(e))

asyncio.run(test())
