DROP TABLE IF EXISTS UserWorkspace;
DROP TABLE IF EXISTS ComputerTimeZone;
DROP TABLE IF EXISTS ComputerMemTotal;
DROP TABLE IF EXISTS ComputerMemUse;
DROP TABLE IF EXISTS ComputerCPUUse;
DROP TABLE IF EXISTS ComputerDskTotal;
DROP TABLE IF EXISTS ComputerDskUse;
DROP TABLE IF EXISTS ComputerNetConnection;
DROP TABLE IF EXISTS ComputerLastHeartbeat;
DROP TABLE IF EXISTS ServerWorkspaces;
DROP TABLE IF EXISTS API_Keys;
DROP TABLE IF EXISTS Users;
DROP TABLE IF EXISTS ComputerName;

CREATE TABLE ComputerName(
    CompID VARCHAR(50),
    CompName VARCHAR(100),
    PRIMARY KEY(CompID)
);
CREATE TABLE ComputerTimeZone(
    CompID VARCHAR(50),
    CompTZ INT,
    PRIMARY KEY(CompID),
    CONSTRAINT fk_CompID_CTZ
        FOREIGN KEY(CompID) 
        REFERENCES ComputerName(CompID)
        ON DELETE CASCADE
);
CREATE TABLE ComputerMemTotal(
    CompID VARCHAR(50) PRIMARY KEY,
    TotalMem BIGINT,
    CONSTRAINT fk_CompID_CMEMTOT
        FOREIGN KEY(CompID) 
        REFERENCES ComputerName(CompID)
        ON DELETE CASCADE
);
CREATE TABLE ComputerMemUse(
    CompID VARCHAR(50),
    SysTime DEC,
    MemUse BIGINT,
    PRIMARY KEY (CompID,SysTime),
    CONSTRAINT fk_CompID_CMEMUSE
        FOREIGN KEY(CompID) 
        REFERENCES ComputerName(CompID)
        ON DELETE CASCADE
);
CREATE TABLE ComputerCPUUse(
    CompID VARCHAR(50),
    SysTime DEC,
    CPUUse DEC,
    PRIMARY KEY (CompID,SysTime),
    CONSTRAINT fk_CompID_CCPUUSE
        FOREIGN KEY(CompID) 
        REFERENCES ComputerName(CompID)
        ON DELETE CASCADE
);
CREATE TABLE ComputerDskTotal(
    CompID VARCHAR(50) PRIMARY KEY,
    TotalDsk BIGINT,
    CONSTRAINT fk_CompID_CDSKTOT
        FOREIGN KEY(CompID) 
        REFERENCES ComputerName(CompID)
        ON DELETE CASCADE
);
CREATE TABLE ComputerDskUse(
    CompID VARCHAR(50),
    SysTime DEC,
    DskUse BIGINT,
    PRIMARY KEY (CompID,SysTime),
    CONSTRAINT fk_CompID_CDSKUSE
        FOREIGN KEY(CompID) 
        REFERENCES ComputerName(CompID)
        ON DELETE CASCADE
);
CREATE TABLE ComputerNetConnection(
    CompID VARCHAR(50),
    ConnID VARCHAR(50),
    SysTime DEC,
    Speed DEC,
    PRIMARY KEY(CompID,ConnID,SysTime),
    CONSTRAINT fk_CompID_CNETCONN
        FOREIGN KEY(CompID) 
        REFERENCES ComputerName(CompID)
        ON DELETE CASCADE
);
CREATE TABLE ComputerLastHeartbeat(
    CompID VARCHAR(50),
    SysTime DEC,
    PRIMARY KEY(CompID),
    CONSTRAINT fk_CompID_CHEARTBEATLAST
        FOREIGN KEY(CompID) 
        REFERENCES ComputerName(CompID)
        ON DELETE CASCADE
);
CREATE TABLE Users(
    UserID INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    UserEmail VARCHAR(75),
    UserPassHash VARCHAR(64)

);
CREATE TABLE ServerWorkspaces(
    workspaceID VARCHAR(75),
    workspaceSetup JSON,
    PRIMARY KEY(workspaceID)

);
CREATE TABLE UserWorkspace(
    workspaceID VARCHAR(75) PRIMARY KEY,
    UserID INT,
    CONSTRAINT fk_userID_Workspaces FOREIGN KEY (UserID) REFERENCES Users(UserID) ON DELETE CASCADE,
    CONSTRAINT fk_WorkspaceID_UserWorkSpace FOREIGN KEY(workspaceID) REFERENCES ServerWorkspaces(workspaceID) ON DELETE CASCADE
);
CREATE TABLE API_Keys(
    KeyHash VARCHAR (70) PRIMARY KEY,
    OwnerUserID INT,
    Active BOOL,
    FOREIGN KEY (OwnerUserID) REFERENCES Users(UserID) ON DELETE CASCADE
);