import argparse
from app.services import research

def main():
    parser = argparse.ArgumentParser(description="Autonomous AI Web Research Agent")
    parser.add_argument("--query", required=True, help="Research question")
    parser.add_argument("--no-cache", action="store_true", help="Disable cached results")
    args = parser.parse_args()
    result = research(args.query, use_cache=not args.no_cache)
    print("\n" + "=" * 72)
    print("AUTONOMOUS RESEARCH REPORT")
    print("=" * 72 + "\n")
    print(result["report"])
    print(f"\nResearch ID: {result['id']}")
    if result.get("errors"):
        print("\nWarnings:")
        for error in result["errors"]:
            print(f"- {error}")

if __name__ == "__main__":
    main()
