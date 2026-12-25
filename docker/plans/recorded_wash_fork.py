def wash_fork(robot_list):
   # robot_list = [robot2,robot3]
   # 0: SubTask 1: Wash the Fork
   # 1: Go to the Fork using robot3.
   GoToObject(robot_list[1],'Fork')
   # 2: Pick up the Fork using robot3.
   PickupObject(robot_list[1],'Fork')
   # 3: Go to the Sink using robot3.
   GoToObject(robot_list[1],'Sink')
   # 4: Put the Fork in the Sink using robot3.
   PutObject(robot_list[1],'Fork', 'Sink')
   # 5: Switch on the Faucet to clean the Fork using robot2.
   SwitchOn(robot_list[0],'Faucet')
   # 6: Wait for a while to let the Fork clean.
   time.sleep(5)
   #7 : Switch off Faucet after cleaning fork using Robot2
   SwitchOff(robot_list[0], 'Faucet')
   #8 : Pick up cleaned fork from sink by Robot3
   PickupObject (robot_list[1], 'Fork')

def put_fork_in_bowl(robot_list):
   ## Robot list = [Robot3]
   ## Subtask : Put cleaned fork in bowl
   ## Step1 : Go to Bowl with cleaned fork by Robot3
   GoToObject(robot_list[0], 'Bowl')
   ## Step2 : Put cleaned fork in bowl by Robot3
   PutObject(robot_list[0], 'Fork', 'Bowl')

# Execute SubTask 1 with team of Robots [Robot2,Robot3]
wash_fork([robots[1],robots[2]])

# Execute SubTask 2 with Robot [Robot3]
put_fork_in_bowl([robots[2]])

# Task wash the fork and put it in the bowl is done
