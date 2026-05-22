import time
import torch
from phoenix.infrastructure.llm_engine import LLMEngine
from phoenix.config import get_settings

def benchmark_inference():
    settings = get_settings()
    llm = LLMEngine(settings.llm)
    
    prompt = "Resume la importancia de la inteligencia artificial en la logística moderna en 200 palabras."
    
    print(f"Benchmarking LLM: {settings.llm.model_path}")
    print(f"Hardware: {'GPU' if torch.cuda.is_available() else 'CPU'}")
    
    t0 = time.time()
    result = llm.generate_sync(
        system_prompt="Eres un experto en tecnología.",
        user_message=prompt
    )
    t1 = time.time()
    
    duration = t1 - t0
    tokens = result.get("token_count", 0)
    
    if tokens == 0:
        # Fallback if token count not available
        tokens = len(result["content"].split()) * 1.3 # Rough estimate
    
    tps = tokens / duration
    
    print("\n--- Benchmark Results ---")
    print(f"Duration: {duration:.2f}s")
    print(f"Total Tokens: {tokens}")
    print(f"Tokens/Second: {tps:.2f}")
    print(f"Content length: {len(result['content'])} characters")

if __name__ == "__main__":
    benchmark_inference()
