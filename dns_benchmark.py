#!/usr/bin/env python3
import argparse
import sys
import os

# Prevent Windows encoding issues on stdout/stderr
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        try:
            sys.stdout.reconfigure(errors='replace')
            sys.stderr.reconfigure(errors='replace')
        except Exception:
            pass

import json
import time
import statistics
import socket
import concurrent.futures
from concurrent.futures import ThreadPoolExecutor

# Rich CLI library imports
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

# Setup console
console = Console()

# Configuration path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "config.json")

# Default config
DEFAULT_CONFIG = {
    "dns_servers": [
        {"name": "Google DNS", "ip": "8.8.8.8"},
        {"name": "Google DNS Secondary", "ip": "8.8.4.4"},
        {"name": "Cloudflare DNS", "ip": "1.1.1.1"},
        {"name": "Cloudflare DNS Secondary", "ip": "1.0.0.1"},
        {"name": "Quad9 DNS", "ip": "9.9.9.9"},
        {"name": "AdGuard DNS", "ip": "94.140.14.14"}
    ],
    "domains": [
        "google.com",
        "facebook.com",
        "youtube.com",
        "github.com",
        "wikipedia.org",
        "amazon.com"
    ],
    "settings": {
        "rounds": 10,
        "timeout": 2.0
    }
}

def load_config():
    """Load configuration from config.json. Create one if it does not exist."""
    if not os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_CONFIG, f, indent=2)
            return DEFAULT_CONFIG
        except Exception as e:
            console.print(f"[bold red]Warning: Could not create config file: {e}[/bold red]")
            return DEFAULT_CONFIG
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        console.print(f"[bold red]Error: Configuration file is corrupted. Using defaults. Error: {e}[/bold red]")
        return DEFAULT_CONFIG

def save_config(config):
    """Save configuration to config.json."""
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
        return True
    except Exception as e:
        console.print(f"[bold red]Error saving config file: {e}[/bold red]")
        return False

def is_valid_ip(ip):
    """Validate IPv4 or IPv6 address."""
    try:
        socket.inet_aton(ip)
        return True
    except socket.error:
        try:
            socket.inet_pton(socket.AF_INET6, ip)
            return True
        except socket.error:
            return False

def is_valid_domain(domain):
    """Basic validation for domain name."""
    if " " in domain or "." not in domain or len(domain) < 3:
        return False
    return True

def resolve_dns(nameserver, domain, timeout):
    """Resolve a domain A record using a specific nameserver and return duration in ms."""
    import dns.resolver
    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers = [nameserver]
    resolver.timeout = timeout
    resolver.lifetime = timeout
    
    try:
        start_time = time.perf_counter()
        resolver.resolve(domain, 'A')
        elapsed = (time.perf_counter() - start_time) * 1000.0
        return elapsed
    except Exception:
        return None

def color_latency(val):
    """Format and color latency values for table representation."""
    if val is None or val == float('inf'):
        return "[dim red]N/A[/dim red]"
    if val < 30:
        return f"[bold green]{val:.2f} ms[/bold green]"
    elif val < 80:
        return f"[yellow]{val:.2f} ms[/yellow]"
    else:
        return f"[red]{val:.2f} ms[/red]"

def run_benchmark(rounds_override=None, timeout_override=None):
    """Run the DNS benchmark."""
    config = load_config()
    dns_servers = config.get("dns_servers", [])
    domains = config.get("domains", [])
    settings = config.get("settings", {})
    
    rounds = rounds_override if rounds_override is not None else settings.get("rounds", 10)
    timeout = timeout_override if timeout_override is not None else settings.get("timeout", 2.0)
    
    if not dns_servers:
        console.print("[bold red]Error: No DNS servers configured. Use 'add-dns' to add some.[/bold red]")
        return
    if not domains:
        console.print("[bold red]Error: No domains configured. Use 'add-domain' to add some.[/bold red]")
        return
        
    console.print(Panel(
        Text.assemble(
            ("⚡ DNS Speed Benchmark ⚡\n", "bold cyan"),
            ("Rounds: ", "dim"), (f"{rounds}", "bold green"), (" | "),
            ("Timeout: ", "dim"), (f"{timeout}s", "bold green"), (" | "),
            ("Servers: ", "dim"), (f"{len(dns_servers)}", "bold green"), (" | "),
            ("Domains: ", "dim"), (f"{len(domains)}", "bold green")
        ),
        border_style="cyan",
        title="[bold white]DNS Benchmarker[/bold white]"
    ))
    
    # 1. Warm-up round (to eliminate cold-start bias)
    console.print("\n[bold yellow]🔥 Performing Warm-up Round (1 query per domain/server)...[/bold yellow]")
    warmup_total = len(dns_servers) * len(domains)
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=40),
        TaskProgressColumn(),
        transient=True,
        console=console
    ) as progress:
        task = progress.add_task(description="Warming up resolver caches...", total=warmup_total)
        
        with ThreadPoolExecutor(max_workers=min(20, warmup_total)) as executor:
            futures = []
            for server in dns_servers:
                for domain in domains:
                    futures.append(executor.submit(resolve_dns, server['ip'], domain, timeout))
            
            for _ in concurrent.futures.as_completed(futures):
                progress.advance(task)
                
    console.print("[green]✔ Warm-up round completed.[/green]")
    
    # 2. Main benchmark
    console.print("\n[bold blue]🚀 Running Benchmark...[/bold blue]")
    benchmark_total = len(dns_servers) * len(domains) * rounds
    dns_results = {server['ip']: [] for server in dns_servers}
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=40),
        TaskProgressColumn(),
        TextColumn("({task.completed}/{task.total} queries)"),
        console=console
    ) as progress:
        task = progress.add_task(description="Testing DNS servers...", total=benchmark_total)
        
        with ThreadPoolExecutor(max_workers=min(20, benchmark_total)) as executor:
            futures = {}
            for server in dns_servers:
                for domain in domains:
                    for r in range(rounds):
                        future = executor.submit(resolve_dns, server['ip'], domain, timeout)
                        futures[future] = server['ip']
            
            for future in concurrent.futures.as_completed(futures):
                server_ip = futures[future]
                latency = future.result()
                dns_results[server_ip].append(latency)
                progress.advance(task)
                
    console.print("\n[bold green]✔ Benchmark completed! Processing results...[/bold green]\n")
    
    # 3. Calculate statistics
    stats = []
    for server in dns_servers:
        ip = server['ip']
        name = server['name']
        latencies = dns_results.get(ip, [])
        successful = [l for l in latencies if l is not None]
        
        total_queries = len(latencies)
        success_queries = len(successful)
        success_rate = (success_queries / total_queries) * 100.0 if total_queries > 0 else 0.0
        
        if success_queries > 0:
            avg_lat = sum(successful) / success_queries
            med_lat = statistics.median(successful)
            min_lat = min(successful)
            max_lat = max(successful)
            jitter = statistics.pstdev(successful)
        else:
            avg_lat = float('inf')
            med_lat = float('inf')
            min_lat = 0.0
            max_lat = 0.0
            jitter = 0.0
            
        stats.append({
            "name": name,
            "ip": ip,
            "success_rate": success_rate,
            "avg": avg_lat,
            "median": med_lat,
            "min": min_lat,
            "max": max_lat,
            "jitter": jitter
        })
        
    # Sort: Successful ones first sorted by median latency, then dead ones
    stats.sort(key=lambda x: (0 if x["success_rate"] > 0 else 1, x["median"]))
    
    # 4. Draw beautiful table
    table = Table(title="🏆 DNS Benchmark Results", show_lines=True)
    table.add_column("Rank", justify="center", style="bold")
    table.add_column("DNS Server Name", style="cyan")
    table.add_column("IP Address", style="magenta")
    table.add_column("Success Rate", justify="right")
    table.add_column("Avg Latency", justify="right")
    table.add_column("Median Latency", justify="right")
    table.add_column("Min Latency", justify="right")
    table.add_column("Max Latency", justify="right")
    table.add_column("Jitter (StdDev)", justify="right")
    
    medals = ["🥇", "🥈", "🥉"]
    
    for idx, s in enumerate(stats):
        rank_str = medals[idx] if idx < len(medals) and s["success_rate"] > 0 else str(idx + 1)
        
        success_style = "green" if s["success_rate"] == 100.0 else "yellow" if s["success_rate"] > 50.0 else "red"
        success_rate_str = f"[{success_style}]{s['success_rate']:.1f}%[/{success_style}]"
        
        # Color row components
        name_str = f"[bold green]{s['name']}[/bold green]" if idx == 0 and s["success_rate"] > 0 else s["name"]
        
        table.add_row(
            rank_str,
            name_str,
            s["ip"],
            success_rate_str,
            color_latency(s["avg"]),
            color_latency(s["median"]),
            color_latency(s["min"]),
            color_latency(s["max"]),
            f"{s['jitter']:.2f} ms" if s["success_rate"] > 0 else "[dim red]N/A[/dim red]"
        )
        
    console.print(table)
    
    # Show fastest DNS summary
    fastest = stats[0]
    if fastest["success_rate"] > 0:
        console.print(Panel(
            f"[bold green]🎉 Winner: {fastest['name']} ({fastest['ip']})[/bold green]\n"
            f"It resolved domains with a median latency of [bold green]{fastest['median']:.2f} ms[/bold green] "
            f"and a success rate of [bold green]{fastest['success_rate']:.1f}%[/bold green].",
            border_style="green",
            expand=False
        ))

def main():
    parser = argparse.ArgumentParser(
        description="Beautiful DNS Benchmarking CLI tool written in Python.",
        epilog="Examples:\n"
               "  python dns_benchmark.py run\n"
               "  python dns_benchmark.py run --rounds 20 --timeout 1.5\n"
               "  python dns_benchmark.py add-dns 'Cloudflare' '1.1.1.1'\n"
               "  python dns_benchmark.py add-domain 'pantip.com'",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Subcommand to run")
    
    # Subcommand: run
    run_parser = subparsers.add_parser("run", help="Run the DNS benchmark")
    run_parser.add_argument("--rounds", type=int, help="Override number of rounds to check each domain")
    run_parser.add_argument("--timeout", type=float, help="Override DNS query timeout in seconds")
    
    # Subcommand: list
    subparsers.add_parser("list", help="List current DNS servers and domains")
    
    # Subcommand: add-dns
    add_dns_parser = subparsers.add_parser("add-dns", help="Add a new DNS server")
    add_dns_parser.add_argument("name", type=str, help="Name of the DNS provider (e.g. Google)")
    add_dns_parser.add_argument("ip", type=str, help="IP address of the DNS server")
    
    # Subcommand: remove-dns
    remove_dns_parser = subparsers.add_parser("remove-dns", help="Remove a DNS server by IP")
    remove_dns_parser.add_argument("ip", type=str, help="IP address of the DNS server to remove")
    
    # Subcommand: add-domain
    add_domain_parser = subparsers.add_parser("add-domain", help="Add a new target domain")
    add_domain_parser.add_argument("domain", type=str, help="Domain name to resolve (e.g. google.com)")
    
    # Subcommand: remove-domain
    remove_domain_parser = subparsers.add_parser("remove-domain", help="Remove a target domain")
    remove_domain_parser.add_argument("domain", type=str, help="Domain name to remove")
    
    # Subcommand: set-rounds
    set_rounds_parser = subparsers.add_parser("set-rounds", help="Set default number of rounds")
    set_rounds_parser.add_argument("rounds", type=int, help="Number of rounds")
    
    # Subcommand: set-timeout
    set_timeout_parser = subparsers.add_parser("set-timeout", help="Set default DNS query timeout")
    set_timeout_parser.add_argument("timeout", type=float, help="Timeout in seconds")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(0)
        
    config = load_config()
    
    if args.command == "run":
        run_benchmark(rounds_override=args.rounds, timeout_override=args.timeout)
        
    elif args.command == "list":
        # Render DNS servers table
        dns_table = Table(title="🖥 Configured DNS Servers", show_lines=True)
        dns_table.add_column("Server Name", style="cyan")
        dns_table.add_column("IP Address", style="magenta")
        for s in config.get("dns_servers", []):
            dns_table.add_row(s["name"], s["ip"])
            
        # Render Domains table
        domain_table = Table(title="🌐 Target Domains To Resolve", show_lines=True)
        domain_table.add_column("Domain", style="green")
        for d in config.get("domains", []):
            domain_table.add_row(d)
            
        # Settings
        settings = config.get("settings", {})
        console.print(Panel(
            f"[bold cyan]Settings:[/bold cyan]\n"
            f"Default Rounds: [bold yellow]{settings.get('rounds', 10)}[/bold yellow]\n"
            f"Default Timeout: [bold yellow]{settings.get('timeout', 2.0)}s[/bold yellow]",
            title="Configuration Info"
        ))
        console.print(dns_table)
        console.print(domain_table)
        
    elif args.command == "add-dns":
        name = args.name.strip()
        ip = args.ip.strip()
        
        if not is_valid_ip(ip):
            console.print(f"[bold red]Error: Invalid IP address format: {ip}[/bold red]")
            sys.exit(1)
            
        dns_servers = config.get("dns_servers", [])
        # Check if already exists
        if any(s["ip"] == ip for s in dns_servers):
            console.print(f"[bold yellow]DNS server with IP {ip} already exists.[/bold yellow]")
            sys.exit(0)
            
        dns_servers.append({"name": name, "ip": ip})
        config["dns_servers"] = dns_servers
        if save_config(config):
            console.print(f"[bold green]✔ Added DNS server: {name} ({ip})[/bold green]")
            
    elif args.command == "remove-dns":
        ip = args.ip.strip()
        dns_servers = config.get("dns_servers", [])
        original_len = len(dns_servers)
        dns_servers = [s for s in dns_servers if s["ip"] != ip]
        
        if len(dns_servers) == original_len:
            console.print(f"[bold yellow]No DNS server found with IP: {ip}[/bold yellow]")
        else:
            config["dns_servers"] = dns_servers
            if save_config(config):
                console.print(f"[bold green]✔ Removed DNS server with IP: {ip}[/bold green]")
                
    elif args.command == "add-domain":
        domain = args.domain.strip().lower()
        if not is_valid_domain(domain):
            console.print(f"[bold red]Error: Invalid domain name format: {domain}[/bold red]")
            sys.exit(1)
            
        domains = config.get("domains", [])
        if domain in domains:
            console.print(f"[bold yellow]Domain {domain} is already in the list.[/bold yellow]")
            sys.exit(0)
            
        domains.append(domain)
        config["domains"] = domains
        if save_config(config):
            console.print(f"[bold green]✔ Added domain: {domain}[/bold green]")
            
    elif args.command == "remove-domain":
        domain = args.domain.strip().lower()
        domains = config.get("domains", [])
        if domain not in domains:
            console.print(f"[bold yellow]Domain {domain} not found in the list.[/bold yellow]")
        else:
            domains.remove(domain)
            config["domains"] = domains
            if save_config(config):
                console.print(f"[bold green]✔ Removed domain: {domain}[/bold green]")
                
    elif args.command == "set-rounds":
        rounds = args.rounds
        if rounds <= 0:
            console.print("[bold red]Error: Rounds must be a positive integer.[/bold red]")
            sys.exit(1)
            
        config.setdefault("settings", {})["rounds"] = rounds
        if save_config(config):
            console.print(f"[bold green]✔ Default rounds set to: {rounds}[/bold green]")
            
    elif args.command == "set-timeout":
        timeout = args.timeout
        if timeout <= 0:
            console.print("[bold red]Error: Timeout must be positive.[/bold red]")
            sys.exit(1)
            
        config.setdefault("settings", {})["timeout"] = timeout
        if save_config(config):
            console.print(f"[bold green]✔ Default timeout set to: {timeout}s[/bold green]")

if __name__ == "__main__":
    main()
