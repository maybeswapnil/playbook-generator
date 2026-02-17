# Installation Verification Checklist

Use this checklist to verify your installation is complete and working.

## ✅ Installation Steps

### 1. Clone Repository
```bash
git clone https://github.com/yourusername/playbook-agent.git
cd playbook-agent
```
- [ ] Repository cloned
- [ ] In correct directory

### 2. Install Dependencies
```bash
pip install -r requirements.txt
pip install -e .
```
- [ ] All dependencies installed
- [ ] No error messages
- [ ] Package installed in editable mode

### 3. Verify Python Version
```bash
python --version  # Should be 3.11+
```
- [ ] Python 3.11 or higher

### 4. Test Imports
```bash
python tests/test_imports.py
```
Expected output:
```
✓ State imports working
✓ Tools imports working
✓ Nodes imports working
✓ Agent imports working
✓ CLI imports working
✅ All imports successful!
```
- [ ] All imports successful
- [ ] No import errors

### 5. Run Demo
```bash
python demo.py
```
Expected: Beautiful terminal output showing architecture
- [ ] Demo runs without errors
- [ ] See architecture tree
- [ ] See features table

### 6. Test CLI Help
```bash
playbook-agent --help
playbook-agent generate --help
```
- [ ] CLI command available
- [ ] Help text displays

### 7. Configure API Key
```bash
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```
- [ ] .env file created
- [ ] API key added

### 8. Test Generation (Optional - requires API key)
```bash
export ANTHROPIC_API_KEY=your_key_here
playbook-agent generate "Simple test task"
```
- [ ] Playbook generated
- [ ] No errors

## 🔧 Troubleshooting

### Import Error: langchain.text_splitter
**Problem:** `ModuleNotFoundError: No module named 'langchain.text_splitter'`

**Solution:**
```bash
pip install langchain-text-splitters
```

### Import Error: Other modules
**Problem:** Missing modules

**Solution:**
```bash
pip install -r requirements.txt --upgrade
pip install -e .
```

### CLI Not Found
**Problem:** `playbook-agent: command not found`

**Solution:**
```bash
# Use Python module syntax
python -m src.cli generate "query"

# Or reinstall
pip install -e .
```

### API Key Not Set
**Problem:** `ANTHROPIC_API_KEY not found`

**Solution:**
```bash
export ANTHROPIC_API_KEY=your_key_here
# Or add to .env file
```

## ✅ Verification Tests

### Test 1: Import Test
```bash
python tests/test_imports.py
```
✅ Should show: "All imports successful!"

### Test 2: Demo
```bash
python demo.py
```
✅ Should show: Architecture tree and features

### Test 3: CLI Help
```bash
playbook-agent --help
```
✅ Should show: Usage information

### Test 4: Unit Tests
```bash
pytest tests/ -v
```
✅ Tests should pass (may skip some without API key)

### Test 5: Generate (with API key)
```bash
playbook-agent generate "Discover certificates on HashiCorp Vault"
```
✅ Should generate: Valid YAML playbook

## 📋 Component Checklist

### Core Components
- [ ] State schema (`src/state/schema.py`)
- [ ] Tools (`src/tools/`)
  - [ ] Galaxy tools
  - [ ] Doc tools (RAG)
  - [ ] Validation tools
- [ ] Nodes (`src/nodes/`)
  - [ ] Intent parser
  - [ ] Flow router
  - [ ] Galaxy nodes (4)
  - [ ] Doc nodes (4)
  - [ ] Playbook nodes (3)
- [ ] Agent (`src/agent/graph.py`)
- [ ] CLI (`src/cli.py`)

### Documentation
- [ ] README.md
- [ ] QUICKSTART.md
- [ ] INSTALLATION.md
- [ ] PROJECT_SUMMARY.md
- [ ] docs/ARCHITECTURE.md
- [ ] docs/USER_GUIDE.md
- [ ] docs/FLOW_DIAGRAM.md
- [ ] CONTRIBUTING.md

### Configuration
- [ ] requirements.txt
- [ ] setup.py
- [ ] .env.example
- [ ] config/platforms.yaml
- [ ] Makefile

### Tests & Examples
- [ ] tests/test_agent.py
- [ ] tests/test_imports.py
- [ ] examples/example_usage.py
- [ ] demo.py

## 🎯 Success Criteria

Your installation is complete when:

1. ✅ All imports work (`python tests/test_imports.py`)
2. ✅ Demo runs successfully (`python demo.py`)
3. ✅ CLI is accessible (`playbook-agent --help`)
4. ✅ API key is configured (if you want to generate)
5. ✅ Test generation works (optional)

## 🚀 Next Steps

Once verified:

1. Read [QUICKSTART.md](QUICKSTART.md) for usage examples
2. Try example queries
3. Explore [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
4. Review [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## 📞 Getting Help

If verification fails:

1. Check [INSTALLATION.md](INSTALLATION.md) for detailed steps
2. Review error messages carefully
3. Try: `pip install -r requirements.txt --upgrade`
4. Open an issue with error details

---

**Last Updated:** 2024-02-17
