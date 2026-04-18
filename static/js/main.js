/**
 * Main Application logic for Sleep Dashboard D3
 */

let currentUser = "mykhailo";

document.addEventListener("DOMContentLoaded", () => {
    console.log("Initializing Dashboard...");

    document.getElementById("btn-mykhailo").addEventListener("change", () => {
        currentUser = "mykhailo";
        loadDashboard();
    });
    
    document.getElementById("btn-kateryna").addEventListener("change", () => {
        currentUser = "kateryna";
        loadDashboard();
    });

    // Initial load
    loadDashboard();
});

async function loadDashboard() {
    try {
        const summaryData = await d3.json(`/api/sleep/summary?user=${currentUser}`);
        const correlationData = await d3.json(`/api/correlations?user=${currentUser}`);

        if (currentUser === "mykhailo") {
            d3.select("#heatmap-title").text("Sleep Quality Overview (Oura Score)");
        } else {
            d3.select("#heatmap-title").text("Sleep Duration Overview (Apple Health)");
        }

        drawCalendarHeatmap(summaryData, "#calendar-heatmap", loadNightDetail, currentUser);
        drawScatterPlot(correlationData, "#correlation-scatter", currentUser);

        if (summaryData.length > 0) {
            const mostRecent = summaryData[summaryData.length - 1].date;
            loadNightDetail(mostRecent);
        } else {
            d3.select("#sync-timeline").html('<div class="alert alert-info">No data available for this user.</div>');
            d3.select("#night-summary-badges").html("");
        }
    } catch (error) {
        console.error("Error loading dashboard data:", error);
    }
}

/**
 * Loads and renders detailed view for a specific night
 */
async function loadNightDetail(date) {
    console.log(`Loading details for ${date} (${currentUser})...`);
    
    d3.select("#selected-date-label").text(date);
    d3.select("#night-summary-badges").html('<div class="spinner-border spinner-border-sm text-primary" role="status"></div>');

    try {
        const nightData = await d3.json(`/api/sleep/night/${date}?user=${currentUser}`);
        
        drawSyncTimeline(nightData, "#sync-timeline");
        updateSummaryBadges(nightData.summary, currentUser);

    } catch (error) {
        console.error(`Error loading details for ${date}:`, error);
        d3.select("#night-summary-badges").html('<span class="text-danger">Failed to load data</span>');
    }
}

function updateSummaryBadges(summary, user) {
    const container = d3.select("#night-summary-badges");
    container.selectAll("*").remove();

    if (!summary) {
        container.append("span").attr("class", "badge bg-warning text-dark").text("No Summary");
        return;
    }

    if (user === "mykhailo") {
        container.append("span")
            .attr("class", "badge bg-primary me-2")
            .text(`Oura Score: ${summary.score || 'N/A'}`);
        
        container.append("span")
            .attr("class", "badge bg-info text-dark me-2")
            .text(`Sleep: ${(summary.total_sec/3600).toFixed(1)}h`);
            
        container.append("span")
            .attr("class", "badge bg-secondary me-2")
            .text(`HR Avg: ${summary.hr_avg ? summary.hr_avg.toFixed(0) : 'N/A'}`);
    } else {
        container.append("span")
            .attr("class", "badge bg-danger bg-opacity-75 text-white me-2")
            .text(`Apple Sleep: ${(summary.total_sec/3600).toFixed(1)}h`);
            
        container.append("span")
            .attr("class", "badge bg-secondary me-2")
            .text(`HR Avg: ${summary.hr_avg ? summary.hr_avg.toFixed(0) : 'N/A'}`);
    }
}
