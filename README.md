# Dataset Analyzer

## Overview

The Dataset Analyzer is a comprehensive tool designed to streamline the data preprocessing and visualization process. It enables users to upload datasets, clean and handle missing values, detect and treat outliers, convert data types, and create dynamic visualizations with AI assistance.

## Features

* **Null Handling & Imputation:** Supports strategies like drop, forward fill, backward fill, mean, and mode.
* **Duplicate Removal:** Automatically detects and removes duplicate entries.
* **Outlier Detection & Handling:** Includes methods such as Z-score and IQR with options for removal or transformation.
* **Data Type Conversion:** Allows conversion of object columns to integers when necessary.
* **Dynamic Visualizations:** Generate bar, pie, and line charts using AI-powered chart configuration.
* **Processed Data Storage:** Saves cleaned datasets for future analysis and visualization.

## Installation

1. Clone the repository:

   ```bash
   git clone https://github.com/LikhitaMehar/DatasetAnalyzer.git
   cd DatasetAnalyzer
   ```
2. Create a virtual environment:

   ```bash
   python -m venv .venv
   source .venv/bin/activate   # On Windows: .venv\\Scripts\\activate
   ```
3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

## Usage

1. Start the Flask server:

   ```bash
   python app.py
   ```
2. Open your browser and navigate to:

   ```
   http://127.0.0.1:5000
   ```
3. Upload your dataset, preprocess it, handle missing values and outliers, and generate visualizations.

## Project Structure

```
DatasetAnalyzer/
├── app.py               # Flask application
├── preprocessing.py     # Data cleaning and preprocessing logic
├── visualisation.py     # AI-powered visualization module
├── templates/           # HTML templates (index.html)
├── static/              # CSS, JS, and static assets
├── processed/           # Folder for cleaned datasets
├── uploads/             # Folder for uploaded files
├── requirements.txt     # Dependencies
└── README.md            # Project documentation
```

## Technologies Used

* **Python** (Flask, Pandas, Plotly)
* **Groq LLaMA 3 API** (AI chart generation)
* **Tailwind CSS** (Frontend styling)
* **Git & GitHub** (Version control)

## How It Helps Industries

* Automates data cleaning, reducing preprocessing time.
* Enhances decision-making with AI-driven visualizations.
* Improves data reliability by handling missing values and outliers effectively.
* Facilitates quick insights for industries like retail, finance, HR, and supply chain.

## Contributing

Contributions are welcome! Please fork the repository, make changes, and submit a pull request.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
