# NIST Community Resilience — Installation Guide

## 1. Prerequisites

- Python 3.10 or newer
- Git
- Jupyter Notebook or VS Code with Jupyter extension
- [Ollama](https://ollama.com/) for the local RAG assistant
- An internet connection for crawling municipal websites and for optional source-data refreshes

## 2. Clone Repository

```bash
git clone https://github.com/ArjunRay123/NIST-CommunityResilience.git
cd NIST-CommunityResilience
```

## 3. Install Dependencies

Create and activate a Conda environment:

```bash
conda create -n nist-resilience python=3.11 pip -y
conda activate nist-resilience
```

Install required packages:

```bash
python -m pip install -r requirements.txt
```

Install the local embedding and language models:

```bash
ollama pull embeddinggemma
ollama pull llama3.2:3b
```

Ollama is required only for the local RAG assistant. Skip these two commands if you are only reproducing the homepage-accessibility figure.

## 4. Reproduce the homepage-accessibility figure

The figure-instruction notebook is [Reproduce_USCityURL_Accessibility.ipynb](Reproduce_USCityURL_Accessibility.ipynb). It uses the committed audit CSV and does not crawl websites.

1. Confirm the `nist-resilience` environment from section 3 is active.
2. Open `Reproduce_USCityURL_Accessibility.ipynb` from the repository root.
3. Select that Python environment and click **Run All**.
4. Confirm `figures/USCityURL_Accessibility.png` was created.

The notebook reads `datasets_USCityPipeline/USCityURL_audit.csv`. No internet connection is required after the Python packages are installed.
