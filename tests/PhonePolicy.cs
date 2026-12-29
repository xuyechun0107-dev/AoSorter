using System;
class PhonePolicy {
    static void Require(bool yes) { if (!yes) throw new Exception("Unexpected policy decision"); }
    static void Main() {
        Require(PhoneDriver.Phone(@"USB\VID_05AC&PID_12A8\fixture"));
        foreach (string id in new [] {
            @"USB\VID_05AC&PID_12A8&MI_01\fixture",
            @"USB\VID_05AC&PID_1227\fixture",
            @"USB\VID_05AC&PID_1281\fixture",
            @"USB\VID_05AC&PID_12AB&RESTORE_MODE\fixture",
            @"USB\VID_1234&PID_12A8\fixture",
            @"USB\VID_05AC&PID_12A8\"})
            Require(!PhoneDriver.Phone(id));
        foreach (string service in new [] {"usbccgp","appleusb","", "custom"})
            Require(!PhoneDriver.Conflict(service));
        foreach (string service in new [] {"libusb0","libusbk","winusb"})
            Require(PhoneDriver.Conflict(service));
        Console.WriteLine("PASS USB parent, interface, recovery, DFU and driver rules");
    }
}
