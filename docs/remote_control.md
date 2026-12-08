# Remote Controlling Lyrics

This section walks you through the steps to get Vista connected and controlled from a second laptop.

This feature is useful to allow one user to be in charge of searching, scrolling through lyrics and managing Vista while  the output is displayed in OBS studio running in a different laptop

## 1. Installations

Ensure Vista is installed in both laptops.

Also confirm that you have the latest versions of Vista on both laptops. Remote connectivity was introduced in version v0.2.0. So any newer version will work just fine.


## 2. Connectivity

For remote controlling to work, we need to ensure both laptops are connected to the same wifi, or using ethernet cable to connect both laptops.

> N/B: You do not need to have internet for this feature to work. Just wifi without internet in it will work just fine.

## 3. Host Setup

The host laptop is the one that is running OBS, that will be used to display the output lyrics. 

You can follow the full guide for a [fresh setup here](getting-started.md#getting-started)

 - **Enable Remote Control**
 We need to make this laptop accept incoming connections. To do that, to to Vista Settings, then ensure you enable the checkbox.

 <img src="./image-3.png" alt="enable-remote-access" height="200">

  > N/B: when it's blue, it's enabled.

 - **Get IP Addresses**
 Once enabled, we need to take note of the IP addresses that are listed and the pairing code

<img src="./image-6.png" alt="addresses-and-pairing-code" height="200">

 > TAKE NOTE OF THE IP ADDRESS THAT STARTS WITH 192.168... OR 172... 
 In my example, I had these addresses: 172.25.0.1:8765, 192.168.1.151:8765, 192.168.137.1:8765

 **Also, take note of the pairing code: F265EF67A68E in my example** Check what you have on your side.


## 4. Second Laptop Setup

The second laptop will be used to select lyrics, that will be displayed on the first laptop we just finished setting up.

You can follow the full guide for a [fresh setup here](getting-started.md#getting-started) in case you have not installed Vista yet

- **Connect to remote address**

    1. Click on the "Connect to another vista output" button to open the dialog shown on the image below
    
    2. Enter the address from the first laptop into the 'Host Address' input and the pairing code as illustrated below then connect.

        <img src="./image-7.png" alt="connect-to-remote-computer" height="200">


    3. If the connection is accepted, you should see the settings page looking like below. The settings tab will change name to "Connection".

        
        <img src="./image-8.png" alt="connected-to-remote" height="200">


**NOW YOU ARE CONNECTED TO THE HOST VISTA AND YOU CAN START SELECTING LYRICS FROM YOUR LAPTOP THAT WILL BE DISPLAYED ON THE SECOND LAPTOP**

