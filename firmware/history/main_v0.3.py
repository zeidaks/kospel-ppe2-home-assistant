# Drošais starts + atgriešanās pie vecās versijas, ja jaunā neiet.
import os, time
fs = os.listdir()
if "nostart" not in fs:
    if "trying" in fs and "kospel_old.py" in fs:
        # iepriekšējā palaišana ar jauno versiju neizdevās -> atjaunojam veco
        os.rename("kospel.py", "kospel_bad.py")
        os.rename("kospel_old.py", "kospel.py")
        os.remove("trying")
    try:
        import kospel
    except Exception as e:
        print("kospel kļūda:", e)
        time.sleep(5)
        import machine
        machine.reset()
