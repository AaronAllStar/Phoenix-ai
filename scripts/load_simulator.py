import asyncio
import time
import httpx
import random
import statistics

API_URL = "http://localhost:8000/v1/agent/query"

SIGNALS = [
    "Necesito un reporte de ventas del último mes.",
    "¿Cuál es el estado del envío 4592?",
    "Agenda una reunión con el equipo de logística mañana a las 10am.",
    "Detecta anomalías en los gastos de marketing.",
    "Evalúa el riesgo de invertir en criptomonedas para el tesoro corporativo.",
    "Optimiza la ruta de distribución en CDMX.",
    "Resume los puntos clave de la última junta directiva.",
]

async def send_signal(client, signal_id):
    signal = random.choice(SIGNALS)
    payload = {
        "text": signal,
        "tenant_id": "tenant_1",
        "metadata": {"signal_id": signal_id}
    }
    
    start_time = time.time()
    try:
        response = await client.post(API_URL, json=payload, timeout=30.0)
        latency = (time.time() - start_time) * 1000
        return {
            "status": response.status_code,
            "latency": latency,
            "success": response.status_code == 200
        }
    except Exception as e:
        return {
            "status": "error",
            "latency": (time.time() - start_time) * 1000,
            "success": False,
            "error": str(e)
        }

async def main(num_signals=100, concurrency=10):
    print(f"Starting Load Simulation: {num_signals} signals, concurrency={concurrency}")
    
    async with httpx.AsyncClient() as client:
        semaphore = asyncio.Semaphore(concurrency)
        
        async def wrapped_send(i):
            async with semaphore:
                return await send_signal(client, i)
        
        start_total = time.time()
        tasks = [wrapped_send(i) for i in range(num_signals)]
        results = await asyncio.gather(*tasks)
        total_time = time.time() - start_total
        
    # Analyze results
    latencies = [r["latency"] for r in results if r["success"]]
    success_count = sum(1 for r in results if r["success"])
    error_count = num_signals - success_count
    
    print("\n--- Results ---")
    print(f"Total Time: {total_time:.2f}s")
    print(f"Throughput: {num_signals / total_time:.2f} signals/sec")
    print(f"Success Rate: {(success_count / num_signals) * 100:.2f}%")
    print(f"Errors: {error_count}")
    
    if latencies:
        print(f"Avg Latency: {statistics.mean(latencies):.2f}ms")
        print(f"P95 Latency: {statistics.quantiles(latencies, n=20)[18]:.2f}ms") # P95
        print(f"Min Latency: {min(latencies):.2f}ms")
        print(f"Max Latency: {max(latencies):.2f}ms")

if __name__ == "__main__":
    import sys
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    asyncio.run(main(num_signals=count, concurrency=5))
