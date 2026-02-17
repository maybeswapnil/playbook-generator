"""Example usage of the Ansible Playbook Agent."""

import os
from dotenv import load_dotenv
from src.agent import AnsiblePlaybookAgent

# Load environment variables
load_dotenv()


def example_vault_discovery():
    """Example: Discover certificates and keys on HashiCorp Vault."""
    print("=" * 80)
    print("Example 1: HashiCorp Vault Certificate Discovery")
    print("=" * 80)

    agent = AnsiblePlaybookAgent()

    query = "Discover certificates and keys on HashiCorp Vault"
    print(f"\nQuery: {query}\n")

    playbook = agent.generate(query)

    print("Generated Playbook:")
    print("-" * 80)
    print(playbook)
    print("-" * 80)

    # Save to file
    with open("examples/vault_discovery.yml", "w") as f:
        f.write(playbook)
    print("\n✓ Saved to: examples/vault_discovery.yml\n")


def example_aws_ec2():
    """Example: Deploy application on AWS EC2."""
    print("=" * 80)
    print("Example 2: AWS EC2 Deployment")
    print("=" * 80)

    agent = AnsiblePlaybookAgent()

    query = "Deploy a web application on AWS EC2 with auto-scaling"
    print(f"\nQuery: {query}\n")

    playbook = agent.generate(query)

    print("Generated Playbook:")
    print("-" * 80)
    print(playbook)
    print("-" * 80)

    with open("examples/aws_ec2_deploy.yml", "w") as f:
        f.write(playbook)
    print("\n✓ Saved to: examples/aws_ec2_deploy.yml\n")


def example_kubernetes():
    """Example: Configure Kubernetes namespace with RBAC."""
    print("=" * 80)
    print("Example 3: Kubernetes RBAC Setup")
    print("=" * 80)

    agent = AnsiblePlaybookAgent()

    query = "Create a Kubernetes namespace with RBAC for a development team"
    print(f"\nQuery: {query}\n")

    playbook = agent.generate(query)

    print("Generated Playbook:")
    print("-" * 80)
    print(playbook)
    print("-" * 80)

    with open("examples/k8s_rbac.yml", "w") as f:
        f.write(playbook)
    print("\n✓ Saved to: examples/k8s_rbac.yml\n")


def example_streaming():
    """Example: Stream intermediate steps."""
    print("=" * 80)
    print("Example 4: Streaming Intermediate Steps")
    print("=" * 80)

    agent = AnsiblePlaybookAgent()

    query = "Configure PostgreSQL primary-replica replication"
    print(f"\nQuery: {query}\n")

    print("Streaming intermediate states:\n")

    states = agent.generate(query, stream=True)

    for i, state_update in enumerate(states, 1):
        for node_name, node_state in state_update.items():
            print(f"\n[Step {i}] Node: {node_name}")
            if "current_node" in node_state:
                print(f"  Current: {node_state['current_node']}")
            if "route" in node_state and node_state["route"]:
                print(f"  Route: {node_state['route']}")
            if "intent" in node_state and node_state["intent"]:
                intent = node_state["intent"]
                print(f"  Intent: {intent.action} on {intent.platform}")

    # Extract final playbook
    if states:
        last_state = states[-1]
        final_node_state = list(last_state.values())[0]
        playbook = final_node_state.get("final_playbook", "")

        if playbook:
            print("\n" + "=" * 80)
            print("Final Playbook:")
            print("=" * 80)
            print(playbook)


if __name__ == "__main__":
    # Check for API key
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("Error: ANTHROPIC_API_KEY not set")
        print("Please set your API key: export ANTHROPIC_API_KEY=your_key")
        exit(1)

    # Run examples
    print("\n" + "=" * 80)
    print("ANSIBLE PLAYBOOK AGENT - EXAMPLES")
    print("=" * 80 + "\n")

    try:
        example_vault_discovery()
        # example_aws_ec2()
        # example_kubernetes()
        # example_streaming()

    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
