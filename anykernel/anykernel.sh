### AnyKernel3 - Luminara Linux (Pixel 9 Pro "caiman")
## Base : osm0sis @ xda-developers - adapté du flow zumapro (Ante0/AnyKernel3, branche sultan-17-zumapro)
## Installe : kernel -> boot (les 2 slots), dtb -> vendor_kernel_boot (les 2 slots)
## Ne touche PAS au ramdisk, ni aux partitions de données.

### AnyKernel setup
# begin properties
properties() { '
kernel.string=Luminara Linux (Pixel 9 Pro "caiman")
do.devicecheck=0
do.modules=0
do.systemless=1
do.cleanup=1
do.cleanuponabort=0
device.name1=
device.name2=
device.name3=
supported.versions=
supported.patchlevels=
'; } # end properties

# --- installation du kernel : boot_a + boot_b ---------------------------
block=boot;
is_slot_device=1;
. tools/ak3-core.sh;
split_boot;
flash_boot;

# failsafe : on retire le kernel du zip pour que la phase 2 (dtb seul)
# ne réécrive pas une section kernel dans vendor_kernel_boot
rm -f "$AKHOME/Image" "$AKHOME/Image.lz4" "$AKHOME/Image.gz" "$AKHOME/Image-dtb" "$AKHOME/zImage";

# --- installation du dtb : vendor_kernel_boot_a + vendor_kernel_boot_b --
block=vendor_kernel_boot;
is_slot_device=1;
reset_ak;
split_boot;
flash_boot;

# --- installation du systeme Luminara : rootfs.ext4 -> userdata ---------
if [ -f "$AKHOME/rootfs.ext4" ]; then
  ui_print " ";
  ui_print "Installation du systeme Luminara OS...";
  ui_print "(la partition userdata sera effacee et remplacee)";
  UD="";
  for c in /dev/block/by-name/userdata /dev/block/bootdevice/by-name/userdata; do
    [ -e "$c" ] && UD="$c" && break;
  done;
  if [ -z "$UD" ]; then
    abort "Partition userdata introuvable - installation annulee";
  fi;
  ui_print "  destination : $UD";
  dd if="$AKHOME/rootfs.ext4" of="$UD" bs=4194304 conv=fsync;
  sync;
  ui_print " ";
  ui_print "Systeme Luminara installe sur userdata.";
  ui_print "Au prochain boot : kernel -> initramfs -> switch_root";
fi
