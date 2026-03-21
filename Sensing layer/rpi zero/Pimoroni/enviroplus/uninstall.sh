printf "It's recommended you run these steps manually.\n"
printf "If you want to run the full script, open it in\n"
printf "an editor and remove 'exit 1' from below.\n"
exit 1
pip uninstall enviroplus
pip3 uninstall enviroplus
cp /home/pi/Pimoroni/config-backups/config.preinstall-enviroplus-2021-05-13-07-19-58.txt /boot/config.txt
rm -r /home/pi/Pimoroni/enviroplus
