# Metroprop Scraper

This project is a web scraper designed to extract property details from `metroprop.in` and store them locally as JSON, with images uploaded to Firebase Storage. It's set up using Python 3.11, Docker, and virtual environments for a clean and isolated development experience.

## Project Structure

```text
metroprop-scraper/
├── data/               # Local storage for JSON exports
├── src/
│   ├── main.py         # The scraping script
│   └── utils/          # Helper functions for Firebase (currently not used, but good for future expansion)
├── .env                # Secret keys (API keys, Firebase bucket name)
├── Dockerfile          # Docker configuration
├── docker-compose.yml  # Docker execution settings
├── requirements.txt    # Python dependencies
└── serviceAccountKey.json # Your Firebase key (keep this secret!)
```

## Prerequisites

Before you begin, ensure you have the following installed:

*   **Docker Desktop:** This is essential for running the project in a containerized environment. You can download it from [Docker's official website](https://www.docker.com/products/docker-desktop/).
*   **Firebase Service Account Key:** You will need a Firebase service account key in JSON format to authenticate with Firebase Storage. This file should be named `serviceAccountKey.json`.

## Setup

1.  **Navigate to the project directory:**
    ```bash
    cd metroprop-scraper
    ```

2.  **Place your Firebase JSON key:**
    Download your Firebase service account key (in JSON format) from your Firebase project settings and place it in the root of the `metroprop-scraper/` directory. Rename the file to `serviceAccountKey.json`.

3.  **Configure Environment Variables:**
    Open the `.env` file in the root directory and update the placeholder values with your actual Firebase bucket name and any other relevant IDs.
    ```bash
    AGENT_ID="0ONAEDFCgkOj99lNmXKzVl0zrc43" # Replace with your agent ID
    ORG_ID="uX3SJdFLjjaXmfss6DJt"         # Replace with your organization ID
    FIREBASE_BUCKET="your-app-id.appspot.com" # Replace with your Firebase Storage bucket name
    FIREBASE_KEY_PATH="serviceAccountKey.json"
    ```

## Running the Scraper

Once you have completed the setup, you can run the scraper using Docker Compose:

1.  **Open your terminal** in the `metroprop-scraper/` directory.
2.  **Build and run the Docker container:**
    ```bash
    docker-compose up --build
    ```
    This command will:
    *   Build the Docker image based on the `Dockerfile`.
    *   Install all Python dependencies listed in `requirements.txt`.
    *   Run the `main.py` script inside the container.

## Output

*   **Scraped Data:** After the script completes, a JSON file named `all_properties.json` will be created in the `data/` directory. This file will contain a list of all scraped property details, including the public URLs of the uploaded images.
*   **Uploaded Images:** Images scraped from the property pages will be uploaded to your Firebase Storage bucket under the `property_images/` path.

## Important Notes

*   **Listing Page Structure:** The `get_all_property_links` function in `src/main.py` currently assumes that property links on the listing page start with `https://metroprop.in/property/`. If the website's structure changes, this function may need to be updated to correctly identify property links.
*   **Error Handling:** Basic error handling is included for image downloads and Firebase uploads. You may want to enhance this for more robust production use.
*   **Rate Limiting/Politeness:** The current scraper does not implement any explicit rate limiting or politeness delays. For extensive scraping, consider adding delays between requests to avoid overwhelming the target website.
