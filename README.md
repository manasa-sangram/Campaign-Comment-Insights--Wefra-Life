After Creating Tables in SQLite , Data Cleaning was done

Table 1 : Products

Table 2 : Campaigns 

Noticed these inconsistencies and changed them 
1. Duplicate Product ID names
2. Date format was different in the start_date and end_date column
3. Budget_EUR format was different for different values
4. Dropping Duplicates

Table 3 : Posts 
Noticed these inconsistencies and changed them 
1. Different Platform names : Facebook , Fb , YT and Youtube - created a platform map to map them to the same name
2. Dropped duplicates
3. 2 impressions were missing  - Kept those values as none ( We dont know how the post made impressions but still worth knowing)

