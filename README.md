# TrafficIQ v2 - Step 1 se 5 (YOLO26 + GPU)

Ye bilkul naya aur chhota project hai. Sirf **gaadi counting** (upar aur neeche alag). Baaki features (speed, jam, website) baad ke steps mein.

## Test video kahan se laayein?
Real traffic video mujhse download nahi ho sakta, aap browser se laa sakte ho:
1. **Sabse best: khud record karo.** Phone se kisi footbridge/overbridge se sadak ki 1-2 minute ki video (phone ko **seedha, hilaye bina**, landscape mein). Apna data = copyright ka jhanjhat nahi, aur interview mein "mera apna data" bolna achha lagta hai.
2. **Free stock sites:** pexels.com/videos ya pixabay.com/videos par "traffic", "highway", "road top view" search karo. Download se pehle us video ka licence padho.
3. **Kaisi video chuno:** camera **fixed** ho (hilta na ho), thoda upar se sadak dikhe, din ki roshni, 720p ya 1080p, gaadiyan 1-2 direction mein jaati hon.

Bada video ho to 60 second ka clip banao:
```powershell
python trim_video.py --video C:\Users\aap\Downloads\highway.mp4 --start 0 --seconds 60 --width 1280
python traffic_counter.py --video videos\clip.mp4
```
(Output video jo program banata hai wo `outputs\result.mp4` mein milti hai; wo aapke laptop par run ke baad banti hai.)

## Folder
```
TrafficIQ_V2\
  check_gpu.py          <- GPU check karta hai
  traffic_counter.py    <- main program (YAHI samajhna hai)
  preview_line.py       <- Step 2: line ki sahi jagah dhoondo
  check_accuracy.py     <- Step 2: program vs aapki haath ki ginti
  trim_video.py         <- bade video se chhota clip
  lane_setup.py         <- Step 3: lanes mouse se banao (lanes.json)
  lanes.py              <- Step 3: lane ka logic
  calibrate.py          <- Step 4: speed ke liye sadak par rectangle mark karo
  speed.py              <- Step 4: speed ka logic
  check_speed.py        <- Step 4: speed ki galti naapo
  measure_speed.py      <- Step 4: video se gaadi ki ASLI speed naapo (frame-by-frame)
  congestion.py         <- Step 5: traffic level + ruki gaadi ka logic
  requirements.txt
  videos\               <- apna traffic.mp4 yahan rakho
  outputs\              <- result.mp4 aur events.csv yahan banegi
  tests\                <- bina GPU ke logic test
```

## Setup (PowerShell, TrafficIQ_V2 folder ke andar) - sirf ek baar

**Step 1: NVIDIA driver check**
```powershell
nvidia-smi
```
Table dikhe (upar "CUDA Version: 12.x ya 13.x" likha hoga) to theek. "not recognized" aaye to nvidia.com se RTX 4050 ka driver install karo aur laptop restart karo.

**Step 2: virtual environment**
```powershell
python --version                      # 3.10 ya usse naya hona chahiye
python -m venv venv
.\venv\Scripts\Activate.ps1           # "scripts disabled" aaye: Set-ExecutionPolicy -Scope Process Bypass
```

**Step 3: PyTorch (GPU wala) - YE SABSE ZAROORI HAI**
Windows par seedha `pip install ultralytics` karoge to **CPU wala** PyTorch lagega aur GPU use nahi hogi.
1. Browser mein kholo: https://pytorch.org/get-started/locally/
2. Chuno: **Stable -> Windows -> Pip -> Python -> CUDA (latest)**
3. Neeche jo command dikhe wahi copy karke chalao. Dikhegi kuch aisi:
   `pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cuXXX`
   (XXX = CUDA version ka number; wo number `nvidia-smi` ke "CUDA Version" se chhota ya barabar hona chahiye.)

**Step 4: baaki packages**
```powershell
pip install -r requirements.txt
```

**Step 5: GPU check**
```powershell
python check_gpu.py
```
Dikhna chahiye: `GPU mil gayi? : True` aur `GPU naam : NVIDIA GeForce RTX 4050 Laptop GPU`.
Agar `False` aaye: `pip uninstall torch torchvision -y` karo, phir Step 3 dobara.

## Chalao
1. Apna video `videos\traffic.mp4` naam se rakho.
2. ```powershell
   python traffic_counter.py --video videos\traffic.mp4
   ```
Pehli baar YOLO26 ke weights internet se download honge (thoda time lagega).

**Kya dikhega:** window mein video, hare boxes, `car #5` jaise ID, laal line, upar-left mein counts aur FPS. `q` dabao to band. Khatam hone par terminal mein final count, aur `outputs\result.mp4` + `outputs\events.csv` (har count ka time, ID, type, direction).

## Settings jo aap badal sakte ho
| Option | Matlab | Example |
|---|---|---|
| `--model` | `yolo26n.pt` tez, `yolo26s.pt` balance (default), `yolo26m.pt` zyada accurate | `--model yolo26m.pt` |
| `--line` | line ki jagah (0 upar, 1 neeche) | `--line 0.5` |
| `--imgsz` | bada = chhoti gaadiyan better, slow | `--imgsz 640` |
| `--conf` | kam = zyada detections, zyada galat boxes | `--conf 0.3` |
| `--no-show` | window band, thoda tez | |

## Agar kuch na chale
| Dikkat | Kya karo |
|---|---|
| `GPU nahi mili` | Step 3 dobara (CUDA wala torch) |
| `Model 'yolo26s.pt' load nahi hua` | `pip install -U ultralytics` aur internet check |
| `Video nahi khula` | file ka naam/folder check |
| FPS kam | laptop charger par + Windows "High performance"; `--no-show`; `--imgsz 640` ya `--model yolo26n.pt` |
| Count galat | line ko gaadiyon ke beech wali jagah par rakho (`--line`); `--model yolo26m.pt` try karo |

## Test (bina GPU)
```powershell
python -m unittest discover -s tests -v
```

## Licence (ek line)
Ultralytics YOLO26 AGPL-3.0 (ya paid Enterprise) hai. Padhai/portfolio ke liye theek; commercial product ke liye licence dekho: https://www.ultralytics.com/license


---

# STEP 2 - Line sahi karo aur accuracy naapo

**Goal:** pata karna ki program ka count kitna sahi hai, aur use behtar karna. Andaze se nahi, ginti se.

## 2A. Line ki sahi jagah (2 minute)
```powershell
python preview_line.py --video videos\traffic.mp4 --at 5
```
Slider hilao. `--at 5` matlab video ke 5vein second ka frame (jahan gaadiyan dikhein). Achhi line:
- gaadiyon ke **raste ko aadi (perpendicular)** kaate,
- jahan gaadiyan **badi aur saaf** dikhein (bahut door ki chhoti gaadiyan nahi),
- jahan gaadiyan **atakti ya ruki hui na ho** (signal ke paas nahi),
- frame ke bilkul kinare par nahi.

`s` dabao to value print hogi, jaise `--line 0.55`. Window na khule to: `python preview_line.py --video videos\traffic.mp4 --line 0.55 --save-only` aur `outputs\preview.jpg` dekho.

## 2B. Chhota test clip chalao (60 second)
```powershell
python traffic_counter.py --video videos\traffic.mp4 --line 0.55 --max-seconds 60 --save-crops
```
`--save-crops` har counted gaadi ki chhoti photo `outputs\counted\` mein rakhta hai.

## 2C. Khud ginti karo (zaroori!)
Video ke **wahi pehle 60 second** khud dekho aur gino: kitni car, motorcycle, bus, truck line cross karti hain. Video ko pause karke ginna. Ye "sahi jawab" (ground truth) hai. Bina iske accuracy ka koi matlab nahi.

## 2D. Compare
```powershell
python check_accuracy.py --car 41 --motorcycle 12 --bus 2 --truck 5
```
(apne numbers daalo). Do accuracy aati hain:
- **Total accuracy**: sirf kul sankhya. Ek gaadi chhooti aur ek extra gini gayi to ye 100% dikha deti hai.
- **Strict accuracy**: class ki galtiyan bhi giniti hain. **Ye imaandar wali hai.**

## 2E. Galti dhoondo aur sudhaaro (ek baar mein ek cheez badlo!)
| Problem | Matlab | Try karo |
|---|---|---|
| Program **zyada** gine | ek gaadi ko 2 ID mili ya line par gaadiyan atak rahi | line ki jagah badlo, `--conf 0.3`, `--model yolo26m.pt` |
| Program **kam** gine | gaadi detect nahi hui / track toota | `--conf 0.2`, `--imgsz 1280`, `--model yolo26m.pt` |
| Class galat (car <-> truck) | strict accuracy kam | `--model yolo26m.pt`, bada `--imgsz` |
| FPS bahut kam | GPU par load zyada | `--imgsz 640`, `--model yolo26n.pt`, `--no-show` |

`outputs\counted\` ki photos dekh kar pakdo: ek hi gaadi ki do photos = double count; bike ki photo `truck` naam se = class galat.

## 2F. Apna experiment table banao (interview mein kaam aayega)
| Run | model | imgsz | conf | line | haath | program | strict acc | FPS |
|---|---|---|---|---|---|---|---|---|
| 1 | yolo26s | 960 | 0.25 | 0.55 | | | | |
| 2 | yolo26m | 960 | 0.25 | 0.55 | | | | |
| 3 | yolo26s | 640 | 0.25 | 0.55 | | | | |


---

# STEP 3 - Lane-wise counting

**Goal:** sadak ki har lane ka alag count. Jaise: Lane 1 mein 40 gaadiyan, Lane 2 mein 65 (zyada traffic wahan hai).

## Lane kya hoti hai (simple)
Do lanes ke beech ki safed patti = ek **divider line**. 2 dividers = 3 lanes. Camera tirchha dekhta hai (perspective), isliye lines aksar thodi tirchhi dikhti hain, aur hum unhe waisa hi banate hain.

## 3A. Lanes banao (mouse se, 2 minute)
```powershell
python lane_setup.py --video videos\clip.mp4 --at 5
```
- Har divider ke liye **2 click**: pehle line ka **upar wala** point, phir **neeche wala** point (safed patti ke upar).
- `z` = last click wapas, `s` = save (`lanes.json` banegi), `q` = bina save band.
- Pehle left wala divider banao, phir agla. Neeche "dividers: 2 -> lanes: 3" dikhega.

Window na khule to: `python lane_setup.py --video videos\clip.mp4 --dividers "0.40,0,0.30,1;0.60,0,0.70,1"`
(har divider = `x1,y1,x2,y2`, 0 se 1 ke beech; `;` se alag)

## 3B. Chalao
```powershell
python traffic_counter.py --video videos\clip.mp4 --line 0.55 --lanes lanes.json --max-seconds 60 --save-crops
```
Video mein peeli lines aur L1, L2, L3 dikhenge. Aakhir mein terminal mein:
```
=== LANE-WISE ===
Lane 1: down   14 | up    2 | total   16  (27% of traffic)
...
```
`outputs\events.csv` mein ab `lane` column bhi hai, aur crop photos ke naam mein `L2` jaisa lane number.

## 3C. Check karo (accuracy)
Video ke wahi 60 second dobara dekho, aur **ek lane** ke liye haath se gino:
```powershell
python check_accuracy.py --lane 2 --car 20 --motorcycle 5 --bus 1 --truck 3
```
Har lane alag check karo. Agar total sahi hai par lane galat, to dividers ki jagah theek karo.

## Dhyan do
- Lane gaadi ke **center** se tay hoti hai, wo point jahan gaadi counting line cross kare. Do lanes ke beech chalti gaadi kisi ek mein ginegi.
- Dividers ek doosre ko cross na karein.
- Counting line (`--line`) aur lane dividers dono ek saath kaam karte hain: line = "kab gino", divider = "kis lane mein gino".


---

# STEP 4 - Speed (km/h)

**Pehle ye samjho:** camera tirchha dekhta hai, to door ki gaadi kam pixel chalti hai aur paas ki zyada. Isliye "kitne pixel chali" ko seedha km/h nahi bana sakte. Solution: sadak par ek **asli rectangle** (jiski chaudai aur lambai metre mein pata ho) mark karte hain, phir OpenCV pixel ko metre mein badalta hai.

## 4A. Rectangle ke metre kaise pata karein (andaza)
Agar aapne sadak khud naapi nahi, to andaza lagao. Result bhi andaza hi hoga.
- **Chaudai (width):** ek lane ki chaudai. Aam taur par lagbhag 3 se 3.5 metre hoti hai (ye ek andaza hai).
- **Lambai (length):** gaadi ki lambai se tulna: ek car lagbhag 4 metre. Rectangle jitna 2 car lambi dikhe, to length ~8 metre.
- Behtar: agar kuch **jaani hui doori** dikhe (jaise zebra crossing ki patti, lane ki dash lines jinki lambai aap naap sakte ho), to wahi use karo.

## 4B. Rectangle mark karo
```powershell
python calibrate.py --video videos\traffic.mp4 --at 5 --width 3.5 --length 8
```
4 click, **is order mein**: 1 upar-left, 2 upar-right, 3 neeche-right, 4 neeche-left.
(upar = camera se door wala kinara. Left-right = sadak ki chaudai, upar-neeche = sadak ki lambai.)
Rectangle ko **counting line ke aas-paas** rakho aur ek lane ke upar, jahan gaadiyan saaf dikhti hon. `s` = save (`calibration.json`), `z` = undo.
Window na khule: `python calibrate.py --width 3.5 --length 8 --points "0.4,0.5;0.6,0.5;0.7,0.9;0.3,0.9"`

## 4C. Chalao
```powershell
python traffic_counter.py --video videos\traffic.mp4 --lanes lanes.json --calib calibration.json --speed-limit 40 --max-seconds 20 --no-show
```
- Video mein gaadi ke naam ke saath `45km/h` dikhega, aur rectangle magenta (gulabi) mein.
- `--speed-limit 40` se 40 se tez gaadi ka box **laal** ho jata hai.
- Aakhir mein terminal mein `=== SPEED (approximate) ===`, aur `events.csv` mein `speed_kmh` column.

## 4D. Galti naapo (zaroori)
1. Video ke kuch gaadiyon (kam se kam 10-20) ki speed alag tareeke se nikalo: do jaani jagah ke beech ki doori / video ka time (video pause karke second note karo). `speed = doori(m) / time(s) x 3.6`
2. `speed_check.csv` banao:
```
reference_kmh,measured_kmh
42,45
30,28
```
3. `python check_speed.py --csv speed_check.csv`

## Sach (interview ke liye)
- Ye speed **andaza** hai. Rectangle ke metre galat hue to speed bhi usi anupaat mein galat hogi.
- Jab tak check_speed se naapa nahi, "speed accurate hai" mat bolo. "Calibrated approximate estimate" bolo.
- Camera hilne, gaadi ke tracking jitter, aur sadak ka sapaat na hona (flyover/dhalan) bhi galti badhate hain.


## 4E. Asli speed video se naapo (measure_speed.py)
Jab reference speed pata na ho, to **gaadi ki apni lambai** (car ~4.2 m) ko naap ki tarah use karo:
```powershell
python measure_speed.py --video videos\traffic.mp4 --start 5 --distance 4.2
```
1. Ek car chuno. `d` se frame-frame aage badho. Jis frame mein car ka **aage ka bumper** sadak ke kisi nishaan par ho, `m` dabao.
2. Aage badho jab tak car ka **pichhla bumper** usi nishaan par aa jaye (car ne apni lambai jitna safar kiya). Phir `m`.
3. Terminal mein `km/h` print hoga. Shortcut: 50 fps video mein  **speed = 756 / (frames)**  (4.2 m car ke liye).
Wahi car `outputs\result.mp4` mein dekho (`--video outputs\result.mp4`): box par program ki km/h likhi hogi. Dono ko compare karo.


## 4F. Speed per vehicle (speeds.csv)
Ab har gaadi ki speed, rectangle ke andar guzarne ke dauraan ki **median**, terminal mein table ki tarah aur `outputs\speeds.csv` mein aati hai (laal line cross karna zaroori nahi). Ek hi gaadi ko `measure_speed.py` se naapo aur table se compare karo: same `id`, same jagah, same samay.
**Dhyan:** speed jagah ke saath badalti hai (signal se chhutti gaadiyan paas aate-aate tez ho jaati hain). Rectangle jahan hai, wahi ki speed program batata hai. Compare bhi wahi karo.


---

# STEP 5 - Congestion (traffic level) aur ruki hui gaadi

(Speed ko abhi park kiya hai: ye step usse alag chalta hai, calibration nahi chahiye.)

## Idea (simple)
Sirf gaadiyon ki **ginti** se jam nahi pata chalta: 10 gaadiyan tez chal rahi hon to jam nahi hai. Isliye do cheezein dekhte hain:
1. **Kitni gaadiyan** zone mein hain (zone = video ka neeche wala hissa, `--zone-top`; door ki chhoti gaadiyan chhod dete hain)
2. Unmein se **kitni khadi** hain (pichhle 1 second mein apni box-height ke 12% se kam hili)

Level: **LOW, MODERATE, HIGH, SEVERE**. Motion dono taraf asar karta hai:
- gaadiyan zyada par **25% se kam khadi** (chal rahi hain) -> MODERATE se upar nahi ("busy par jam nahi")
- 25% se 60% khadi -> HIGH se upar nahi
- 60% ya zyada khadi -> jam: HIGH ya SEVERE

## Chalao
```powershell
python traffic_counter.py --video videos\traffic.mp4 --lanes lanes.json --congestion --stopped-seconds 8 --no-show
```
(poora video ~2 minute. Jaldi dekhna ho to `--max-seconds 30` jodo.)

## Kya dikhega
- `outputs\result.mp4` mein **upar-right** mein: `Traffic: HIGH (14 gaadi, 62% khadi)` aur har lane ka level (L1, L2...). Cyan patli line = zone ki shuruaat.
- **Ruki gaadi** ka box narangi: `QUEUE 12s` (poori sadak jam hai, isliye normal) ya `STOPPED 12s` (sadak jam nahi, phir bhi ruki: dhyan dene layak).
- Terminal mein `=== CONGESTION ===` (har level mein kitna samay) aur `=== RUKI HUI GAADIYAN ===`.
- Files: `outputs\congestion.csv` (har second ka level) aur `outputs\stopped.csv`.

## Lanes jo sadak ki nahi hain: `--ignore-lanes`
Sabse left aur sabse right wali "lane" aksar plaza, footpath ya doosri sadak hoti hai (apke video mein L1 plaza hai, L5 mein median ke aage ki sadak bhi aati hai). Unhe congestion se hatao:
```powershell
python traffic_counter.py --video videos\traffic.mp4 --lanes lanes.json --congestion --ignore-lanes 1,5 --stopped-seconds 8 --no-show
```
(Isse congestion aur ruki gaadi ki jaanch badalti hai, **counting nahi**: counting un lanes mein bhi chalti rehti hai.)

## Apni sadak ke hisaab se thresholds badlo (zaroori)
`--cong-levels 6,12,18` sirf example hai. Tarika:
1. `result.mp4` mein sabse khali waqt dekho: kitni gaadiyan likhi hain (jaise 2).
2. Sabse bheed wala waqt dekho (jaise 20).
3. Apne hisaab se teen number chuno, jaise `--cong-levels 5,10,16`, aur dobara chalao. Level aankh ko sahi lage tab tak.

## Sach (interview ke liye)
- Level ek **rule-based** andaza hai (ginti + khadi %), koi trained model nahi. Thresholds har camera ke liye khud tune karne padte hain.
- Pixel mein naapte hain, isliye camera hile ya zoom badle to dobara tune karo.
