import requests
import sys

csv_file = 'Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv'
url      = 'http://127.0.0.1:8000/api/analyze'

print('=' * 55)
print('  FULL END-TO-END API TEST')
print('=' * 55)

try:
    with open(csv_file, 'rb') as f:
        r = requests.post(url, files={'file': (csv_file, f, 'text/csv')}, timeout=120)
except Exception as e:
    print(f'[FAIL] Could not connect to server: {e}')
    sys.exit(1)

print(f'HTTP Status       : {r.status_code}')

data = r.json()
ok   = data.get('success', False)

if not ok:
    print(f'[FAIL] API returned error: {data.get("error")}')
    sys.exit(1)

s = data['summary']
total    = s['total']
normal   = s['normal']
anomalies = s['anomalies']
dropped  = s['dropped']

print(f'Success           : {ok}')
print()
print('-' * 55)
print('  ANALYSIS SUMMARY')
print('-' * 55)
print(f'  Total Records   : {total:,}')
print(f'  Normal Traffic  : {normal:,}  ({normal/total*100:.2f}%)')
print(f'  Anomalies       : {anomalies:,}  ({anomalies/total*100:.2f}%)')
print(f'  Dropped Rows    : {dropped:,}')
print()
print('-' * 55)
print('  ANOMALY SAMPLE (top 5)')
print('-' * 55)
for i, row in enumerate(data['anomalies_sample'][:5], 1):
    print(f'  {i}. SrcPort={row["source_port"]:>6}  DstPort={row["destination_port"]:>6}  '
          f'Duration={row["duration"]:>12.1f}ms  PktSize={row["packet_size"]:>8.2f}B')

print()
print('-' * 55)
print('  CHART DATA')
print('-' * 55)
cd = data['chart_data']
print(f'  Labels          : {len(cd["labels"])} data points')
print(f'  Packet Sizes    : {len(cd["packet_sizes"])} values')
print(f'  Durations       : {len(cd["durations"])} values')
print(f'  Total Pkts      : {len(cd["total_pkts"])} values')
print(f'  Packets/s       : {len(cd["packets_per_s"])} values')

print()
print('=' * 55)
print('  [PASS] ALL TESTS PASSED — API IS FULLY WORKING')
print('=' * 55)
