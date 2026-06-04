# IPL Match Scorecard Scraper

## Overview

This project is an automated web scraping application built using Python, Selenium, BeautifulSoup, and Pandas. It extracts detailed IPL (Indian Premier League) match scorecard data from the official IPL website, including batting statistics, bowling statistics, innings information, and match results.

The extracted data is cleaned, structured, and exported into an Excel file for further analysis and reporting.

## Features

* Automatically collects IPL match links from the results page.
* Navigates to individual match scorecards.
* Extracts innings-wise batting statistics.
* Extracts innings-wise bowling statistics.
* Captures match results.
* Parses batter dismissal information using Regular Expressions.
* Handles dynamically loaded web content using Selenium.
* Exports structured data into Excel format.
* Generates a consolidated dataset for cricket analytics.

## Technologies Used

* Python
* Selenium WebDriver
* BeautifulSoup (bs4)
* Pandas
* Regular Expressions (Regex)
* ChromeDriver
* OpenPyXL

## Project Workflow

1. Open IPL Results page.
2. Collect all available match links.
3. Visit each match page.
4. Open the Scorecard section.
5. Extract:

   * Match Result
   * Batting Scorecard
   * Bowling Scorecard
   * Innings Details
6. Clean and structure the data.
7. Export results to Excel.


## Data Extracted

### Batting Statistics

* Batter Name
* Dismissal Type
* Runs
* Balls Faced
* Fours
* Sixes
* Strike Rate

### Bowling Statistics

* Bowler Name
* Overs
* Maidens
* Runs Conceded
* Wickets
* Economy Rate

### Match Information

* Match URL
* Match Result
* Innings



