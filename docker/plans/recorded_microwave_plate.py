def prepare_plate(robot_list):
    # robot_list = [robot3]
    # 0: SubTask 1: Prepare the Plate with Egg and Tomato
    # 1: Go to the Egg using robot3.
    GoToObject(robot_list[0],'Egg')
    # 2: Pick up the Egg using robot3.
    PickupObject(robot_list[0],'Egg')
    # 3: Go to the Plate using robot3.
    GoToObject(robot_list[0],'Plate')
    # 4: Put the Egg on the Plate using robot3.
    PutObject(robot_list[0],'Egg', 'Plate')
    # 5: Go to the Tomato using robot3.
    GoToObject(robot_list[0],'Tomato')
    # 6: Pick up the Tomato using robot3.
    PickupObject(robot_list[0],'Tomato')
    # 7: Go to the Plate using robot3.
    GoToObject(robot_list[0],'Plate')
    #8 : Put the Tomato on the Plate using robot3
    PutObject (robot_list [0], 'Tomato', 'Plate')

def microwave_plate (robot_team):
    #robot_team = [robot1,robot2,robot3]
    #SubTask2 : Microwave The plate
    ##Go to plate with Robot_1
    GoToObject (robot_team [2], 'Plate')
    ##Pickup plate with Robot_1
    PickupObject (robot_team [2], 'Plate')
    ##Go to Microwave with Robot_1
    GoToObject (robot_team [2], 'Microwave')
    ##Open Microwave with Robot_1
    OpenObject (robot_team [0], 'Microwave')
    ##Put plate in Microwave with Robot_1
    PutObject (robot_team [2], 'Plate', 'Microwave')
    ##Close Microwave with Robot_1
    CloseObject (robot_team [0], 'Microwave')
    ##Switch on Microwave with Robot_2
    SwitchOn (robot_team [1], 'Microwave')
    ##Wait for a while to let the food cook.
    time.sleep(5)
    ##Switch off Microwave with Robot_2
    SwitchOff (robot_team [1], 'Microwave')
    ##Open Microwave with Robot_1
    OpenObject (robot_team [0], 'Microwave')
    ##Pickup plate from Microwave with Robot_1
    PickupObject (robot_team [2], 'Plate')
    #Close the microwave using robot 1.
    CloseObject(robot_team[0],'Microwave')
    #Go to the countertop using robot 3.
    GoToObject(robot_team[2],'CounterTop')
    #Put the plate on the countertop using robot 3.
    PutObject(robot_team[2],'Plate', 'CounterTop')

# Execute SubTask 1
prepare_plate([robots[2]])

# Execute SubTask 2
microwave_plate([robots[0],robots[1],robots[2]])

# Task Microwave a plate containing an egg and a tomato is done.
