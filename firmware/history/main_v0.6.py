# Drošais starts + atgriešanās pie vecās versijas, ja jaunā neiet.
# "trying" saturs: "0" = jaunā versija vēl nav palaista, "1" = pirmā palaišana jau notika.
import os, time
fs = os.listdir()
if "nostart" not in fs:
    if "trying" in fs:
        st = open("trying").read().strip()
        with open("boot_log.txt", "a") as f:
            f.write("main: trying=%s\n" % st)
        if st == "0":
            with open("trying", "w") as tf:   # dodam jaunajai versijai vienu iespēju
                tf.write("1")
        elif "kospel_old.py" in fs:
            # jaunā versija neaizgāja līdz MQTT -> atjaunojam veco
            if "kospel_bad.py" in fs:
                os.remove("kospel_bad.py")
            os.rename("kospel.py", "kospel_bad.py")
            os.rename("kospel_old.py", "kospel.py")
            os.remove("trying")
            with open("boot_log.txt", "a") as f:
                f.write("main: ROLLBACK\n")
        else:
            os.remove("trying")
    try:
        import kospel
    except Exception as e:
        print("kospel kļūda:", e)
        import sys
        with open("err.txt", "a") as f:
            sys.print_exception(e, f)
        time.sleep(5)
        import machine
        machine.reset()
