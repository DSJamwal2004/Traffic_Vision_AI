DATASET TITLE: " Heterogeneous Traffic Count Dataset, Pune (Jan 2023)”
Overview
This dataset contains, vehicle class wise traffic counts derived from real time CCTV footage across 3 traffic junctions in Pune, Maharashtra, India. Footage was provided by the Traffic Police Commissioner, Pune, captured over a seven day period from 11 January 2023 to 18 January 2023.
The CCTV footages were of: 5 min, 10 min, 15 min, 20 min, 25 min, 30 min, 45 min, 1 Hour and 24 hours from across three junctions. Raw CCTV footage was recorded independently at each junction/camera, with recording sessions and durations varying by location rather than following a single fixed schedule.
The dataset is intended to support research in urban traffic analysis, congestion modelling, signal timing optimization, vehicle flow prediction, and computer vision benchmarking for traffic surveillance.
Data Source
Provider: Traffic Police Commissioner, Pune
Acquisition mode: Real time CCTV video footage, recorded in varying time intervals
Coverage period: 11 January 2023 – 18 January 2023 (7 days)
Locations: Alankar Chowk, Jehangir Chowk and RTO Chowk
Processing Workflow
Raw CCTV footage was converted into structured vehiclecount records through the following pipeline:
CCTV Acquisition — Continuous video capture from fixed traffic cameras.
Frame Extraction — Video streams decomposed into individual frames at a fixed sampling rate.
YOLO Detection — Object detection performed using a YOLO based model to localize vehicles in each frame.
Vehicle Classification — Detected objects classified into four categories: car, motorbike, bus, truck.
Object Tracking — Multi frame tracking to maintain vehicle identity across consecutive frames and avoid double counting.
NonMaximum Suppression (NMS) — Redundant/overlapping bounding boxes suppressed to retain the most confident detection per object.
Vehicle Counting — Tracked vehicles counted per direction (UP, DOWN, LEFT, RIGHT) within each time bucket.
CSV Generation — Aggregated counts written to structured CSV files at each of the nine temporal resolutions.
System Specifications - The System specifications for the setup used for video processing and creation of the dataset is as show in Table 1. 
Table 1: System Specification
Component 
Description
GPUs 
4x Tesla V100
GPU Memory 
128 GB Total System
CPU 
Intel Xeon E5-2698 v4 2.2 GHz (20-Core)
System Memory 
256 GB RDIMM DDR4
Storage 
2TB SSD
Software
Ubuntu Linux OS
DGX Recommended GPU Driver
Python with required libraries
The GPU based processing infrastructure with high performance computing configuration was made available through the Department of Computer Engineering, COEP Technological University, Pune procured under TEQIP-III (A world bank project) for research work.
Folder Structure
+traffic
    +AlankarChowk
    ¦   +a2
    ¦   ¦       a2_11.csv
    ¦   ¦       a2_11_one.csv
    ¦   ¦       a2_12.csv
    ¦   ¦       a2_12_one.csv
    ¦   ¦       a2_13.csv
    ¦   ¦       a2_13_one.csv
    ¦   ¦       a2_14.csv
    ¦   ¦       a2_14_one.csv
    ¦   ¦       a2_15.csv
    ¦   ¦       a2_15_one.csv
    ¦   ¦       a2_16.csv
    ¦   ¦       a2_16_one.csv
    ¦   ¦       a2_17.csv
    ¦   ¦       a2_17_one.csv
    ¦   ¦       a2_18.csv
    ¦   ¦       a2_18_one.csv
    ¦   ¦       
    ¦   +a3
    ¦           a3_11.csv
    ¦           a3_11_one.csv
    ¦           a3_12.csv
    ¦           a3_12_one.csv
    ¦           a3_13.csv
    ¦           a3_13_one.csv
    ¦           a3_14.csv
    ¦           a3_14_one.csv
    ¦           a3_15.csv
    ¦           a3_15_one.csv
    ¦           a3_16.csv
    ¦           a3_16_one.csv
    ¦           a3_17.csv
    ¦           a3_17_one.csv
    ¦           a3_18.csv
    ¦           a3_18_one.csv
    ¦           
    +JehangirChowk
    ¦   +j1
    ¦   ¦       j1_11.csv
    ¦   ¦       j1_11_one.csv
    ¦   ¦       j1_12.csv
    ¦   ¦       j1_12_one.csv
    ¦   ¦       j1_13.csv
    ¦   ¦       j1_13_one.csv
    ¦   ¦       j1_14.csv
    ¦   ¦       j1_14_one.csv
    ¦   ¦       j1_15.csv
    ¦   ¦       j1_15_one.csv
    ¦   ¦       j1_16.csv
    ¦   ¦       j1_16_one.csv
    ¦   ¦       j1_17.csv
    ¦   ¦       j1_17_one.csv
    ¦   ¦       j1_18.csv
    ¦   ¦       j1_18_one.csv
    ¦   ¦       
    ¦   +j2
    ¦   ¦       j2_11.csv
    ¦   ¦       j2_11_one.csv
    ¦   ¦       j2_12.csv
    ¦   ¦       j2_12_one.csv
    ¦   ¦       j2_13.csv
    ¦   ¦       j2_13_one.csv
    ¦   ¦       j2_14.csv
    ¦   ¦       j2_14_one.csv
    ¦   ¦       j2_15.csv
    ¦   ¦       j2_15_one.csv
    ¦   ¦       j2_16.csv
    ¦   ¦       j2_16_one.csv
    ¦   ¦       j2_17.csv
    ¦   ¦       j2_17_one.csv
    ¦   ¦       j2_18.csv
    ¦   ¦       j2_18_one.csv
    ¦   ¦       
    ¦   +j3
    ¦           j3_11.csv
    ¦           j3_12.csv
    ¦           j3_13.csv
    ¦           j3_14.csv
    ¦           j3_14_one.csv
    ¦           j3_15.csv
    ¦           j3_15_one.csv
    ¦           j3_16.csv
    ¦           j3_16_one.csv
    ¦           j3_17.csv
    ¦           j3_18.csv
    ¦           
    +RTOChowk
        +r1
        ¦       r1_11.csv
        ¦       r1_11_one.csv
        ¦       r1_12.csv
        ¦       r1_12_one.csv
        ¦       r1_13.csv
        ¦       r1_13_one.csv
        ¦       r1_14.csv
        ¦       r1_14_one.csv
        ¦       r1_15.csv
        ¦       r1_15_one.csv
        ¦       r1_16.csv
        ¦       r1_16_one.csv
        ¦       r1_17.csv
        ¦       r1_17_one.csv
        ¦       r1_18.csv
        ¦       r1_18_one.csv
        ¦       
        +r2
        ¦       r2_11.csv
        ¦       r2_11_one.csv
        ¦       r2_12.csv
        ¦       r2_12_one.csv
        ¦       r2_13.csv
        ¦       r2_13_one.csv
        ¦       r2_14.csv
        ¦       r2_14_one.csv
        ¦       r2_15.csv
        ¦       r2_15_one.csv
        ¦       r2_16.csv
        ¦       r2_16_one.csv
        ¦       r2_17.csv
        ¦       r2_17_one.csv
        ¦       r2_18.csv
        ¦       r2_18_one.csv
        ¦       
        +r3
                r3_11.csv
                r3_12.csv
                r3_13.csv
                r3_14.csv
                r3_15.csv
                r3_16.csv
                r3_17.csv
                r3_18.csv
File Naming Convention
Junction Naming Convention
                                           Table 1: Junction naming convention
Prefix
Junction Name
a
Alankar Chowk
j
Jehangir Chowk
r
RTO Chowk
Camera Naming Convention
Each subfolder corresponds to a fixed CCTV camera installed at a specific approach of the intersection.
Examples:
a2 – Camera 2 at Alankar Chowk 
a3 – Camera 3 at Alankar Chowk 
j1 – Camera 1 at Jehangir Chowk 
j2 – Camera 2 at Jehangir Chowk 
j3 – Camera 3 at Jehangir Chowk 
r1 – Camera 1 at RTO Chowk 
r2 – Camera 2 at RTO Chowk 
r3 – Camera 3 at RTO Chowk
File Naming Convention
Two patterns of naming .csv files have been used:
Pattern 1 -  <cameraID>_<date>.csv
             Where:
cameraID denotes the camera identifier (e.g., a2, j3, r1). 
date represents the day of data collection in January 2023.
Table 3: Examples of file name and description
File Name
Description
a2_11.csv
Data recorded by Camera 2 at Alankar Chowk on 11 January 2023
a2_15.csv
Data recorded by Camera 2 at Alankar Chowk on 15 January 2023
j1_18.csv
Data recorded by Camera 1 at Jehangir Chowk on 18 January 2023
r3_14.csv
Data recorded by Camera 3 at RTO Chowk on 14 January 2023
Pattern 2 - <cameraID>_<date>_one.csv
 Some recording sessions exceeded the size or duration of a single CSV file. In such cases, an additional file with the suffix _one was created to continue the same recording session.
Examples:
a2_11.csv → Primary data file for 11 January 2023. 
a2_11_one.csv → Continuation (extension) of a2_11.csv. 
j2_16.csv → Primary data file. 
j2_16_one.csv → Continuation of the same recording.
These extension files should be considered as a direct continuation of the corresponding primary CSV file and can be concatenated during data pre-processing if a continuous time series is required.
Column Description
Table 4- Description of Columns in the dataset
Column
Data Type
Description
Time
HH:MM:SS
Timestamp marking the start of the aggregation interval.
Direction
String
Direction of vehicle movement (UP, DOWN, LEFT, RIGHT).
car
Integer
Number of cars detected during the specified aggregation interval and direction.
motorbike
Integer
Number of motorbikes (two wheelers) detected during the specified aggregation interval and direction.
bus
Integer
Number of buses detected during the specified aggregation interval and direction
truck
Integer
Number of trucks detected during the specified aggregation interval and direction
Intended Uses
SUMO traffic simulation
Traffic flow and congestion pattern analysis
Time series forecasting of vehicle volumes
Signal timing / intersection optimization research
Benchmarking vehicle detection & tracking pipelines
Multimodal urban mobility studies
Known Limitations
Counts depend on YOLO detection accuracy; occlusion, poor lighting, or adverse weather may cause under/overcounting. Vehicle classes are limited to four categories: car, motorbike, bus, truck.  
Ethics & Privacy
Footage was sourced from public traffic monitoring CCTV operated by the Traffic Police Commissioner, Pune.
The released dataset contains only aggregated numerical vehicle counts — no video frames, images, or personally identifiable information (e.g., number plates, faces) are included in this release.
License
This dataset is distributed under the Creative Commons Attribution 4.0 International (CC BY 4.0) license.
Citation
If you use this dataset, please cite:
Matange, A., & Abraham, J. (2026). Heterogeneous Traffic Count Dataset, Pune (Jan 2023). Mendeley Data, V1. https://doi.org/[DOI to be assigned]
Authors & Contact
Ashwini Matange, COEP Technological University Pune, ORCID — 0009-0008-0850-0268, matangea21.comp@coeptech.ac.in
Jibi Abraham, COEP Technological University Pune, ORCID — 0000-0002-2807-9967, ja.comp@coeptech.ac.in 
Acknowledgments
The authors thank the Traffic Police Commissioner, Pune, for providing access to CCTV footage used in generating this dataset.
Authors also thank COEP Technological University for providing facility to carry out the video processing task.
Funding
This work received no specific funding.
