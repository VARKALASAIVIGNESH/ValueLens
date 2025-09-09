class DataVisualizer {
    constructor() {
        console.log("🚀 Initializing DataVisualizer");
        this.chartInstance = null;
        this.initializeElements();
        this.bindEvents();
        this.loadColumns();
    }

    initializeElements() {
        this.chartTypeSelect = document.getElementById("chart_type");
        this.xSelect = document.getElementById("x_col");
        this.ySelect = document.getElementById("y_col");
        this.colorWrapper = document.getElementById("color-select-wrapper");
        this.form = document.getElementById("viz-form");
        this.chartContainer = document.getElementById("chart-container");
        this.canvas = document.getElementById("myChart");
        console.log("📊 Elements found:", {
            chartType: !!this.chartTypeSelect,
            xSelect: !!this.xSelect,
            ySelect: !!this.ySelect,
            form: !!this.form,
            container: !!this.chartContainer,
            canvas: !!this.canvas
        });
    }

    bindEvents() {
        if (this.chartTypeSelect) {
            this.chartTypeSelect.addEventListener("change", () => {
                console.log("🔄 Chart type changed to:", this.chartTypeSelect.value);
                this.loadColumns();
                this.updateColorVisibility();
            });
        }
        if (this.form) {
            this.form.addEventListener("submit", (e) => {
                e.preventDefault();
                console.log("📝 Form submitted");
                this.generateChart();
            });
        }
    }

    async loadColumns() {
        try {
            this.form.classList.add("loading");
            const chartType = this.chartTypeSelect.value;
            console.log("🔄 Loading columns for:", chartType);
            const response = await fetch(`/get_columns_by_type?chart_type=${chartType}`);
            const data = await response.json();
            console.log("📊 Received data:", data);
            if (data.success) {
                this.populateColumns(data.x_cols, data.y_cols, chartType, data.file_used);
                this.showMessage(
                    chartType === "pie" ?
                        `Columns loaded for ${data.file_used}. X: Categories (e.g., State, Date), Y: Any (counts or sums).` :
                        `Columns loaded for ${data.file_used}. X: Categories (e.g., State, Date), Y: Numeric (e.g., Revenue, Customer_Age) or counts.`,
                    "info"
                );
            } else {
                console.error("❌ Failed to load columns:", data.error);
                this.showMessage(data.error || "Failed to load columns. Please preprocess the dataset.", "error");
                this.clearColumns();
            }
        } catch (error) {
            console.error("💥 Error loading columns:", error);
            this.showMessage("Error loading columns: " + error.message, "error");
            this.clearColumns();
        } finally {
            this.form.classList.remove("loading");
        }
    }

    populateColumns(xCols, yCols, chartType, fileName) {
        console.log("🔧 Populating columns:", { xCols, yCols, fileName });
        this.xSelect.innerHTML = '';
        this.xSelect.appendChild(this.createOption("", `Select X column (e.g., State, Date)`));
        xCols.forEach(col => this.xSelect.appendChild(this.createOption(col, col)));
        this.ySelect.innerHTML = '';
        this.ySelect.appendChild(this.createOption("", `Select Y column (e.g., ${chartType === "pie" ? "Any" : "Revenue, Customer_Age"})`));
        yCols.forEach(col => this.ySelect.appendChild(this.createOption(col, col)));
        console.log("✅ Columns populated. X options:", this.xSelect.options.length, "Y options:", this.ySelect.options.length);
        this.updateColorVisibility();
    }

    createOption(value, text) {
        const option = document.createElement("option");
        option.value = value;
        option.textContent = text;
        return option;
    }

    clearColumns() {
        this.xSelect.innerHTML = '<option value="">No columns available</option>';
        this.ySelect.innerHTML = '<option value="">No columns available</option>';
    }

    updateColorVisibility() {
        const chartType = this.chartTypeSelect.value;
        this.colorWrapper.style.display = chartType === "pie" ? "none" : "block";
    }

    async generateChart() {
        const formData = new FormData(this.form);
        const xCol = formData.get("x_col");
        const yCol = formData.get("y_col");
        const chartType = formData.get("chart_type");
        if (!xCol || !yCol) {
            this.showMessage("Please select both X and Y columns", "error");
            this.xSelect.classList.add("form-error");
            this.ySelect.classList.add("form-error");
            return;
        }
        try {
            this.form.classList.add("loading");
            this.showMessage("Generating chart...", "info");
            console.log("📤 Sending visualize request:", { chartType, xCol, yCol });
            const response = await fetch("/visualize", {
                method: "POST",
                body: formData
            });
            const data = await response.json();
            console.log("📥 Visualize response:", data);
            if (data.success) {
                this.xSelect.classList.remove("form-error");
                this.ySelect.classList.remove("form-error");
                this.xSelect.classList.add("form-success");
                this.ySelect.classList.add("form-success");
                this.displayChart(data.chart_config, data.ai_text);
                this.showMessage(data.message || "Chart generated successfully!", "success");
            } else {
                this.xSelect.classList.add("form-error");
                this.ySelect.classList.add("form-error");
                this.showMessage(data.error || "Failed to generate chart. Try a numeric Y column (e.g., Revenue) for bar/line charts.", "error");
            }
        } catch (error) {
            console.error("💥 Error generating chart:", error);
            this.showMessage("Error generating chart: " + error.message, "error");
            this.xSelect.classList.add("form-error");
            this.ySelect.classList.add("form-error");
        } finally {
            this.form.classList.remove("loading");
        }
    }

    displayChart(chartConfig, aiText) {
        if (!this.canvas) {
            console.error("❌ Canvas element not found");
            this.showMessage("Canvas element not found. Check HTML setup.", "error");
            return;
        }
        if (this.chartInstance) {
            this.chartInstance.destroy();
            console.log("🗑️ Previous chart destroyed");
        }
        try {
            const config = JSON.parse(chartConfig);
            console.log("📊 Chart config:", config);
            if (!config.data.labels.length || !config.data.datasets[0].data.length) {
                this.showMessage("No valid data to display. Try a different X/Y combination or numeric Y column (e.g., Revenue).", "error");
                return;
            }
            // Ensure canvas is visible
            this.canvas.style.display = "block";
            this.canvas.width = 800;
            this.canvas.height = 400;
            this.chartInstance = new Chart(this.canvas, config);
            console.log("🎨 Chart rendered successfully");
            if (aiText) {
                let aiTextDiv = this.chartContainer.querySelector(".ai-message");
                if (!aiTextDiv) {
                    aiTextDiv = document.createElement("div");
                    aiTextDiv.className = "ai-message text-gray-700 mt-2";
                    this.chartContainer.insertBefore(aiTextDiv, this.canvas);
                }
                aiTextDiv.textContent = aiText;
            }
        } catch (error) {
            console.error("💥 Error rendering chart:", error);
            this.showMessage("Failed to render chart: " + error.message, "error");
        }
    }

    showMessage(message, type = "info") {
        const existing = document.querySelector('.message-toast');
        if (existing) existing.remove();
        const messageEl = document.createElement("div");
        messageEl.className = `message-toast fixed top-4 right-4 p-4 rounded shadow-lg z-50 max-w-sm ${
            type === "success" ? "bg-green-500 text-white" :
            type === "error" ? "bg-red-500 text-white" :
            "bg-blue-500 text-white"
        }`;
        messageEl.textContent = message;
        document.body.appendChild(messageEl);
        setTimeout(() => {
            if (messageEl.parentNode) messageEl.remove();
        }, 3000);
    }
}

document.addEventListener("DOMContentLoaded", () => {
    console.log("🌐 DOM loaded, creating DataVisualizer");
    new DataVisualizer();
});