/**
 * D3.js Charting Library for Sleep Dashboard
 */

const STAGE_COLORS = {
    "Deep":  "#2C5F8A",
    "REM":   "#9B59B6",
    "Light": "#5DADE2",
    "Awake": "#E74C3C"
};

const tooltip = d3.select("#tooltip");

function showTooltip(event, content) {
    tooltip.style("visibility", "visible")
           .html(content)
           .style("top", (event.pageY - 10) + "px")
           .style("left", (event.pageX + 10) + "px");
}

function hideTooltip() {
    tooltip.style("visibility", "hidden");
}

/**
 * Calendar Heatmap for Sleep Scores / Duration
 */
function drawCalendarHeatmap(data, selector, onDayClick, user) {
    const margin = { top: 20, right: 20, bottom: 20, left: 40 };
    const width = 1000 - margin.left - margin.right;
    const height = 160 - margin.top - margin.bottom;
    const cellSize = 15;

    d3.select(selector).selectAll("*").remove();

    if (!data || data.length === 0) {
        d3.select(selector).html('<div class="text-muted p-3">No data to display.</div>');
        return;
    }

    const svg = d3.select(selector)
        .append("svg")
        .attr("width", width + margin.left + margin.right)
        .attr("height", height + margin.top + margin.bottom)
        .append("g")
        .attr("transform", `translate(${margin.left},${margin.top})`);

    const dateValues = data.map(d => ({
        date: d3.timeParse("%Y-%m-%d")(d.date),
        score: d.score,
        total_sec: d.total_sec
    })).filter(d => d.date);

    const scoreScale = d3.scaleSequential(d3.interpolateRdYlGn).domain([50, 95]);
    const durationScale = d3.scaleSequential(d3.interpolateRdYlGn).domain([4 * 3600, 9 * 3600]);

    const years = d3.groups(dateValues, d => d.date.getFullYear());

    const yearGroup = svg.selectAll(".year")
        .data(years)
        .join("g")
        .attr("class", "year")
        .attr("transform", (d, i) => `translate(0, ${i * cellSize * 8})`);

    yearGroup.append("text")
        .attr("x", -5)
        .attr("y", cellSize * 3.5)
        .attr("text-anchor", "end")
        .attr("font-size", "12px")
        .attr("font-weight", "bold")
        .text(d => d[0]);

    yearGroup.selectAll(".day")
        .data(d => d[1])
        .join("rect")
        .attr("class", "day")
        .attr("width", cellSize - 1)
        .attr("height", cellSize - 1)
        .attr("x", d => d3.timeFormat("%U")(d.date) * cellSize)
        .attr("y", d => d.date.getDay() * cellSize)
        .attr("fill", d => {
            if (!d.total_sec && !d.score) return "#eee";
            return user === "mykhailo" && d.score ? scoreScale(d.score) : durationScale(d.total_sec);
        })
        .on("mouseover", (event, d) => {
            const dateStr = d3.timeFormat("%a, %b %d, %Y")(d.date);
            const valStr = user === "mykhailo" ? `Score: ${d.score || 'N/A'}` : `Duration: ${(d.total_sec/3600).toFixed(1)}h`;
            showTooltip(event, `<strong>${dateStr}</strong><br>${valStr}`);
        })
        .on("mousemove", (event) => {
            tooltip.style("top", (event.pageY - 10) + "px")
                   .style("left", (event.pageX + 10) + "px");
        })
        .on("mouseout", hideTooltip)
        .on("click", (event, d) => {
            onDayClick(d3.timeFormat("%Y-%m-%d")(d.date));
        });
}

/**
 * Synchronized Nightly Timeline (Hypnogram + Room Sensors)
 */
function drawSyncTimeline(nightData, selector) {
    const container = d3.select(selector);
    container.selectAll("*").remove();

    if (!nightData.stages || nightData.stages.length === 0) {
        container.append("div").attr("class", "alert alert-warning").text("No detailed sleep phases for this night.");
        return;
    }

    const margin = { top: 10, right: 30, bottom: 20, left: 60 };
    const width = container.node().getBoundingClientRect().width - margin.left - margin.right;
    
    const allTimes = [
        ...nightData.stages.flatMap(d => [new Date(d.start_time), new Date(d.end_time)]),
        ...nightData.room.map(d => new Date(d.timestamp))
    ];
    const timeDomain = d3.extent(allTimes);

    const x = d3.scaleTime()
        .domain(timeDomain)
        .range([0, width]);

    const xAxis = d3.axisBottom(x).ticks(8);

    // 1. Hypnogram Chart
    const hHeight = 120;
    const hSvg = container.append("div").attr("id", "h-wrap")
        .append("svg")
        .attr("width", width + margin.left + margin.right)
        .attr("height", hHeight + margin.top + margin.bottom)
        .append("g")
        .attr("transform", `translate(${margin.left},${margin.top})`);

    hSvg.selectAll(".stage")
        .data(nightData.stages)
        .join("rect")
        .attr("class", "stage")
        .attr("x", d => x(new Date(d.start_time)))
        .attr("y", d => {
            const stages = ["Awake", "Light", "REM", "Deep"];
            return (stages.indexOf(d.stage) > -1 ? stages.indexOf(d.stage) : 1) * (hHeight / 4);
        })
        .attr("width", d => Math.max(1, x(new Date(d.end_time)) - x(new Date(d.start_time))))
        .attr("height", hHeight / 4 - 2)
        .attr("fill", d => STAGE_COLORS[d.stage] || "#ccc")
        .on("mouseover", (event, d) => showTooltip(event, `Stage: ${d.stage}<br>Duration: ${(d.duration_sec/60).toFixed(0)}m`))
        .on("mouseout", hideTooltip);

    hSvg.append("g")
        .attr("transform", `translate(0,${hHeight})`)
        .call(xAxis);

    hSvg.append("text").attr("x", -50).attr("y", 10).attr("class", "axis-label").text("Stages");

    // 2. Room Sensors
    function drawLineChart(data, yKey, label, colorClass, yDomain) {
        const rHeight = 80;
        const rSvg = container.append("div")
            .append("svg")
            .attr("width", width + margin.left + margin.right)
            .attr("height", rHeight + margin.top + margin.bottom)
            .append("g")
            .attr("transform", `translate(${margin.left},${margin.top})`);

        const y = d3.scaleLinear()
            .domain(yDomain || [d3.min(data, d => d[yKey]) * 0.9, d3.max(data, d => d[yKey]) * 1.1])
            .range([rHeight, 0]);

        const line = d3.line()
            .x(d => x(new Date(d.timestamp)))
            .y(d => y(d[yKey]))
            .curve(d3.curveMonotoneX);

        if (colorClass === "area-co2") {
            const area = d3.area()
                .x(d => x(new Date(d.timestamp)))
                .y0(rHeight)
                .y1(d => y(d[yKey]))
                .curve(d3.curveMonotoneX);
            rSvg.append("path").datum(data).attr("class", "area-co2").attr("d", area);
        }

        rSvg.append("path")
            .datum(data)
            .attr("class", colorClass.replace("area-", "line-"))
            .attr("d", line);

        rSvg.append("g")
            .attr("transform", `translate(0,${rHeight})`)
            .call(xAxis);

        rSvg.append("g").call(d3.axisLeft(y).ticks(3));
        rSvg.append("text").attr("x", -50).attr("y", 10).attr("class", "axis-label").text(label);
    }

    if (nightData.room && nightData.room.length) {
        drawLineChart(nightData.room, "co2", "CO2", "area-co2");
        drawLineChart(nightData.room, "temperature", "Temp", "line-temp");
        drawLineChart(nightData.room, "sound", "Sound", "line-sound");
    }
}

/**
 * Scatter Plot for Room Correlations
 */
function drawScatterPlot(data, selector, user) {
    const margin = { top: 20, right: 30, bottom: 40, left: 50 };
    const width = d3.select(selector).node().getBoundingClientRect().width - margin.left - margin.right;
    const height = 300 - margin.top - margin.bottom;

    d3.select(selector).selectAll("*").remove();

    if (!data || data.length === 0) {
        d3.select(selector).html('<div class="text-muted p-3">No data to display.</div>');
        return;
    }

    const svg = d3.select(selector)
        .append("svg")
        .attr("width", width + margin.left + margin.right)
        .attr("height", height + margin.top + margin.bottom)
        .append("g")
        .attr("transform", `translate(${margin.left},${margin.top})`);

    const x = d3.scaleLinear()
        .domain([d3.min(data, d => d.avg_co2) - 50, d3.max(data, d => d.avg_co2) + 50])
        .range([0, width]);

    const y = d3.scaleLinear()
        .domain([0, d3.max(data, d => d.deep_sec) / 3600 + 0.5])
        .range([height, 0]);

    svg.append("g")
        .attr("transform", `translate(0,${height})`)
        .call(d3.axisBottom(x).ticks(5));

    svg.append("g")
        .call(d3.axisLeft(y).ticks(5));

    svg.append("text")
        .attr("x", width/2)
        .attr("y", height + 35)
        .attr("text-anchor", "middle")
        .attr("font-size", "12px")
        .text("Avg Night CO2 (ppm)");

    svg.append("text")
        .attr("transform", "rotate(-90)")
        .attr("x", -height/2)
        .attr("y", -35)
        .attr("text-anchor", "middle")
        .attr("font-size", "12px")
        .text("Deep Sleep (hours)");

    svg.selectAll("circle")
        .data(data)
        .join("circle")
        .attr("cx", d => x(d.avg_co2))
        .attr("cy", d => y(d.deep_sec / 3600))
        .attr("r", 6)
        .attr("fill", user === "mykhailo" ? "#4A90D9" : "#E87AA0")
        .attr("fill-opacity", 0.6)
        .attr("stroke", user === "mykhailo" ? "#2C5F8A" : "#B24E71")
        .on("mouseover", (event, d) => {
            const scoreText = user === "mykhailo" && d.score ? `<br>Score: ${d.score}` : "";
            showTooltip(event, `Date: ${d.date}<br>CO2: ${d.avg_co2.toFixed(0)} ppm<br>Deep: ${(d.deep_sec/3600).toFixed(1)}h${scoreText}`);
        })
        .on("mouseout", hideTooltip);
}
